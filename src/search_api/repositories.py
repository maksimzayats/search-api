from dataclasses import dataclass
from uuid import UUID

from diwire import Injected
from sqlalchemy import Float, Text, cast, func, select, type_coerce
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from search_api.database import ChunkRow, ClientRow, Database, DocumentRow

# Clients below this similarity are not a match. The typo "NevisWelth" scores 0.64 against
# "john.doe@neviswealth.com", and "Jon Doe" scores 0.55 against "John Doe".
MIN_CLIENT_SIMILARITY = 0.5

# Search needs the document of every chunk it finds, and the client who owns that document.
WITH_DOCUMENT_AND_CLIENT = selectinload(ChunkRow.document).selectinload(DocumentRow.client)


class EmailAlreadyExistsError(Exception):
    """Another client already has this email."""


@dataclass(kw_only=True, slots=True)
class ClientRepository:
    _database: Injected[Database]

    async def add(self, *, client: ClientRow) -> None:
        """Store a new client.

        Raises:
            EmailAlreadyExistsError: If another client has the same email, in any letter case.

        """
        try:
            async with self._database.transaction() as session:
                session.add(client)
        except IntegrityError as error:  # From the unique index on lower(email).
            raise EmailAlreadyExistsError from error

    async def exists(self, *, client_id: UUID) -> bool:
        async with self._database.transaction() as session:
            return await session.get(ClientRow, client_id) is not None

    async def search(self, *, query: str, limit: int) -> list[tuple[ClientRow, float]]:
        """Return the clients that match the query, each with its similarity, best first.

        The similarity is pg_trgm `word_similarity`: how well the query matches the most
        similar part of the name, the email, or the description, from 0 to 1, without letter
        case. "NevisWealth" matches "john.doe@neviswealth.com" at 1.0, and a typo still
        matches. No index: every client is scored, which is fine for one advisor's clients.
        """
        similarity = func.greatest(
            func.word_similarity(query, ClientRow.first_name + " " + ClientRow.last_name),
            func.word_similarity(query, ClientRow.email),
            func.word_similarity(query, func.coalesce(ClientRow.description, "")),
        )
        statement = (
            select(ClientRow, type_coerce(similarity, Float))
            .where(similarity >= MIN_CLIENT_SIMILARITY)
            .order_by(similarity.desc(), ClientRow.id)
            .limit(limit)
        )
        async with self._database.transaction() as session:
            return [(client, score) for client, score in await session.execute(statement)]


@dataclass(kw_only=True, slots=True)
class DocumentRepository:
    _database: Injected[Database]

    async def add(self, *, document: DocumentRow) -> None:
        """Store a new document and its chunks, in one transaction."""
        async with self._database.transaction() as session:
            session.add(document)

    async def search_by_full_text(self, *, query: str, limit: int) -> list[ChunkRow]:
        """Return the chunks that contain a word of the query, best first.

        `plainto_tsquery` stems the words and drops stop words, but joins them with AND.
        Replacing "&" with "|" makes it OR, so "address proof" also finds a chunk that has only
        "address". `ts_rank_cd` puts chunks with more and closer matches first.
        """
        and_query = func.plainto_tsquery("english", query)
        or_query = cast(func.replace(cast(and_query, Text), "&", "|"), TSQUERY)
        statement = (
            select(ChunkRow)
            .options(WITH_DOCUMENT_AND_CLIENT)
            .where(ChunkRow.content_tsv.bool_op("@@")(or_query))
            .order_by(func.ts_rank_cd(ChunkRow.content_tsv, or_query).desc(), ChunkRow.id)
            .limit(limit)
        )
        async with self._database.transaction() as session:
            return list(await session.scalars(statement))

    async def search_by_vector(self, *, embedding: list[float], limit: int) -> list[ChunkRow]:
        """Return the chunks whose embeddings are closest to the given one, best first."""
        statement = (
            select(ChunkRow)
            .options(WITH_DOCUMENT_AND_CLIENT)
            .order_by(ChunkRow.embedding.cosine_distance(embedding))
            .limit(limit)
        )
        async with self._database.transaction() as session:
            return list(await session.scalars(statement))
