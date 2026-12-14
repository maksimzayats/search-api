"""Postgres implementation of `ClientRepository` using SQLAlchemy and `pg_trgm`."""

from dataclasses import dataclass

from sqlalchemy import ColumnElement, Float, Row, Select, case, false, func, select, type_coerce
from sqlalchemy.exc import IntegrityError

from search_api.core.clients.dtos.client_match_dto import ClientMatchDTO
from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.enums.client_matched_field_enum import ClientMatchedFieldEnum
from search_api.core.clients.exceptions.client_email_already_exists_error import (
    ClientEmailAlreadyExistsError,
)
from search_api.core.clients.field_types import ClientId, ClientMatchScore
from search_api.core.clients.infrastructure.postgres.client_model import (
    CLIENT_EMAIL_UNIQUE_INDEX,
    ClientModel,
)
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.shared.field_types import SearchText
from search_api.core.shared.infrastructure.postgres.integrity_errors import violated_constraint_name
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from search_api.foundation.transaction import Transaction

NAME_PARTS = 2
MIN_TRANSPOSED_LENGTH = 4
TRANSPOSED_NAME_SCORE = 0.8


@dataclass(kw_only=True, slots=True)
class PostgresClientRepository(ClientRepository):
    """Client repository on the Postgres `clients` table.

    Maps between `ClientEntity` (core) and `ClientModel` (ORM) and translates unique-email
    database errors into `ClientEmailAlreadyExistsError`.

    Example:
        `search_by_trigram(text="NevisWealth", min_score=0.5, limit=10, transaction=tx)` ->
        `[ClientMatchDTO(client=john, matched_field=EMAIL, score=1.0)]`.
    """

    async def add(self, *, client: ClientEntity, transaction: Transaction) -> ClientEntity:
        """Store a new client and return it.

        Example:
            Unique email `"john.doe@neviswealth.com"` -> inserts row and returns `client`.
            Second client with `"JOHN.DOE@neviswealth.com"` -> catches `uq_clients_email_lower`
            and raises `ClientEmailAlreadyExistsError`.

        Raises:
            ClientEmailAlreadyExistsError: If another client has the same email (any case).

        """
        session = postgres_session(transaction=transaction)
        session.add(self._to_model(client=client))
        try:
            await session.flush()  # Flush here, so a duplicate email fails here, not at commit.
        except IntegrityError as error:
            if violated_constraint_name(error=error) == CLIENT_EMAIL_UNIQUE_INDEX:
                raise ClientEmailAlreadyExistsError(email=client.email) from error
            raise
        return client

    async def get(self, *, client_id: ClientId, transaction: Transaction) -> ClientEntity | None:
        """Return the client with the given ID, or None.

        Example:
            `get(client_id=john_id, transaction=tx)` -> `ClientEntity(first_name="John", ...)`.
        """
        session = postgres_session(transaction=transaction)
        model = await session.get(ClientModel, client_id)
        if model is None:
            return None
        return self._to_entity(model=model)

    async def get_many(
        self,
        *,
        client_ids: list[ClientId],
        transaction: Transaction,
    ) -> list[ClientEntity]:
        """Return the clients with the given IDs, in any order. Unknown IDs are skipped.

        Example:
            `get_many(client_ids=[], transaction=tx)` -> `[]` (no DB round-trip).
            `get_many(client_ids=[john_id, unknown_id], transaction=tx)` -> `[john_entity]`.
        """
        if not client_ids:
            return []
        session = postgres_session(transaction=transaction)
        statement = select(ClientModel).where(ClientModel.id.in_(client_ids))
        models = await session.scalars(statement)
        return [self._to_entity(model=model) for model in models]

    async def search_by_trigram(
        self,
        *,
        text: SearchText,
        min_score: ClientMatchScore,
        limit: int,
        transaction: Transaction,
    ) -> list[ClientMatchDTO]:
        """Return clients whose name, email, or description matches the text, best first.

        Uses pg_trgm `word_similarity(query, field)`: similarity between the query and the
        most similar contiguous word/substring of the field, from 0 to 1, case-insensitive.
        Both sides go through `unaccent` first, so `"jurgen bottcher"` finds Jürgen Böttcher.
        A two-word name with an exact surname scores at least 0.8 for one adjacent swap
        in a given name of at least four characters.
        No index is used (every client is scored), which is fast for an advisor's client book.

        Order: best score first. On equal scores the better name match comes first, then the
        better email match, then the lower ID. So a client who is only mentioned in another
        client's description comes after the client with that name.

        Example:
            Query `"NevisWealth"` against John Doe (`john.doe@neviswealth.com`,
            `"Retired engineer"`): `name_score=0.0`, `email_score=1.0`, `description_score=0.0`
            -> `ClientMatchDTO(client=john, matched_field=EMAIL, score=1.0)`.
            Typo `"NevisWelth"` -> `email_score=0.64` (>= `0.5`, still returned).
        """
        session = postgres_session(transaction=transaction)
        statement = self._trigram_statement(text=text, min_score=min_score, limit=limit)
        rows = await session.execute(statement)
        return [self._client_match_from_row(row=row) for row in rows]

    def _trigram_statement(
        self, *, text: SearchText, min_score: ClientMatchScore, limit: int
    ) -> Select[ClientModel, float, float, float, bool]:
        """Build the query of `search_by_trigram`: one row per matching client, best first.

        Columns: the client, `name_score`, `email_score`, `description_score`, and
        `is_name_query`.
        """
        query = func.unaccent(text)
        # Concatenate first and last name so queries like "Jon Doe" match across the boundary.
        name = func.unaccent(ClientModel.first_name + " " + ClientModel.last_name)
        email = func.unaccent(ClientModel.email)
        transposed = self._transposed_name(text=text, name=name)
        name_score = type_coerce(
            func.greatest(
                func.word_similarity(query, name),
                case((transposed, TRANSPOSED_NAME_SCORE), else_=0.0),
            ),
            Float,
        ).label("name_score")
        email_score = type_coerce(func.word_similarity(query, email), Float).label("email_score")
        # A NULL description would give a NULL score. "" gives 0.0, so every row has three
        # floats for `_client_match_from_row` to compare.
        description_score = type_coerce(
            func.word_similarity(query, func.unaccent(func.coalesce(ClientModel.description, ""))),
            Float,
        ).label("description_score")
        is_name_query = (
            transposed
            | self._every_word_matches(query=query, field=name + " " + email, min_score=min_score)
        ).label("is_name_query")
        best_score = func.greatest(name_score, email_score, description_score)
        return (
            select(ClientModel, name_score, email_score, description_score, is_name_query)
            .where(best_score >= min_score)
            # The ID is the last key, so the order of equal matches is the same on every call.
            .order_by(best_score.desc(), name_score.desc(), email_score.desc(), ClientModel.id)
            .limit(limit)
        )

    def _transposed_name(
        self, *, text: SearchText, name: ColumnElement[str]
    ) -> ColumnElement[bool]:
        """Allow one adjacent swap in a given name only with an exact surname.

        One swap destroys most trigrams of a short word like "Jhon". Compare only
        complete names so partial names and document queries get no extra credit.
        """
        words = text.lower().split(maxsplit=NAME_PARTS)
        if len(words) != NAME_PARTS or len(words[0]) < MIN_TRANSPOSED_LENGTH:
            return false()
        first, last = words
        variants = [
            first[:index] + first[index : index + 2][::-1] + first[index + 2 :] + " " + last
            for index in range(len(first) - 1)
        ]
        return func.lower(name).in_([func.unaccent(variant) for variant in variants])

    def _every_word_matches(
        self,
        *,
        query: ColumnElement[str],
        field: ColumnElement[str],
        min_score: ClientMatchScore,
    ) -> ColumnElement[bool]:
        """Return SQL that is true when every word of the query is similar to a part of the field.

        It tells a query for a person (`"aya ben saleem"`) from a query that also asks for
        something else (`"gallagher passport"`): `"passport"` matches no name and no email.

        Example:
            Query `"gallagher passport"`, field `"Thomas Gallagher tg@example.ie"` ->
            `"gallagher"` scores 1.0 and `"passport"` 0.0 -> false.
        """
        word = func.regexp_split_to_table(func.btrim(query), r"\s+").column_valued("word")
        every_word = select(func.bool_and(func.word_similarity(word, field) >= min_score))
        # bool_and of no rows is NULL. A query always has a word, but the port promises a bool.
        return func.coalesce(every_word.scalar_subquery(), False)

    def _client_match_from_row(
        self, *, row: Row[ClientModel, float, float, float, bool]
    ) -> ClientMatchDTO:
        """Pick the winning field of a `_trigram_statement` row and clamp the score to 0..1.

        On a tie, priority is `NAME` > `EMAIL` > `DESCRIPTION` (Python's `max` keeps the first).

        Example:
            `name_score=0.8, email_score=0.8, description_score=0.1` ->
            `ClientMatchDTO(client=..., matched_field=NAME, score=0.8, ...)`.
        """
        model, name_score, email_score, description_score, is_name_query = row
        field_scores = [
            (ClientMatchedFieldEnum.NAME, name_score),
            (ClientMatchedFieldEnum.EMAIL, email_score),
            (ClientMatchedFieldEnum.DESCRIPTION, description_score),
        ]
        matched_field, score = max(field_scores, key=lambda field_score: field_score[1])
        return ClientMatchDTO(
            client=self._to_entity(model=model),
            matched_field=matched_field,
            # Keep the score inside the 0..1 range that `ClientMatchScore` promises.
            score=min(1.0, max(0.0, score)),
            is_name_query=is_name_query,
        )

    def _to_model(self, *, client: ClientEntity) -> ClientModel:
        """Convert immutable `ClientEntity` to `ClientModel` (`social_links`: tuple -> list)."""
        return ClientModel(
            id=client.id,
            first_name=client.first_name,
            last_name=client.last_name,
            email=client.email,
            description=client.description,
            social_links=list(client.social_links),
        )

    def _to_entity(self, *, model: ClientModel) -> ClientEntity:
        """Convert ORM `ClientModel` to `ClientEntity` (`social_links`: list -> tuple)."""
        return ClientEntity(
            id=model.id,
            first_name=model.first_name,
            last_name=model.last_name,
            email=model.email,
            description=model.description,
            social_links=tuple(model.social_links),
        )
