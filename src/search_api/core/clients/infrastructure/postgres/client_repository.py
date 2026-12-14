"""Postgres implementation of `ClientRepository` using SQLAlchemy and `pg_trgm`."""

from dataclasses import dataclass
from operator import itemgetter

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
    """Store clients and search their profiles with Postgres trigrams."""

    async def add(self, *, client: ClientEntity, transaction: Transaction) -> ClientEntity:
        """Store a new client and return it.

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
        """Return the client with the given ID, or None."""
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
        """Return the clients with the given IDs, in any order. Unknown IDs are skipped."""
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
        """Score every profile in the advisor's book, ignoring case and accents."""
        session = postgres_session(transaction=transaction)
        statement = self._trigram_statement(text=text, min_score=min_score, limit=limit)
        rows = await session.execute(statement)
        return [self._client_match_from_row(row=row) for row in rows]

    def _trigram_statement(
        self, *, text: SearchText, min_score: ClientMatchScore, limit: int
    ) -> Select[ClientModel, float, float, float, bool]:
        """Rank by the best field, breaking ties by name, email and finally ID.

        Separately, check whether all query words identify the person. A search
        for "Gallagher passport" can find Gallagher without putting the client
        above the passport.
        """
        query = func.unaccent(text)
        # Concatenate first and last name so queries like "Jon Doe" match across the boundary.
        name = func.unaccent(ClientModel.first_name + " " + ClientModel.last_name)
        email = func.unaccent(ClientModel.email)
        transposed = self._transposed_name(text=text, name=name)
        name_score = self._name_score(query=query, name=name, transposed=transposed)
        email_score = type_coerce(func.word_similarity(query, email), Float).label("email_score")
        description_score = self._description_score(query=query)

        matches_person = self._every_word_matches(
            query=query, field=name + " " + email, min_score=min_score
        )
        is_name_query = (transposed | matches_person).label("is_name_query")
        best_score = func.greatest(name_score, email_score, description_score)
        return (
            select(ClientModel, name_score, email_score, description_score, is_name_query)
            .where(best_score >= min_score)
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
        first_name, last_name = words
        variants = []
        for index in range(len(first_name) - 1):
            swapped = self._swap_adjacent_letters(first_name=first_name, index=index)
            variants.append(func.unaccent(f"{swapped} {last_name}"))
        return func.lower(name).in_(variants)

    def _swap_adjacent_letters(self, *, first_name: str, index: int) -> str:
        before = first_name[:index]
        swapped = first_name[index + 1] + first_name[index]
        after = first_name[index + 2 :]
        return before + swapped + after

    def _name_score(
        self,
        *,
        query: ColumnElement[str],
        name: ColumnElement[str],
        transposed: ColumnElement[bool],
    ) -> ColumnElement[float]:
        similarity = func.word_similarity(query, name)
        swap_score = case((transposed, TRANSPOSED_NAME_SCORE), else_=0.0)
        return type_coerce(func.greatest(similarity, swap_score), Float).label("name_score")

    def _description_score(self, *, query: ColumnElement[str]) -> ColumnElement[float]:
        # An empty description scores zero so all three scores are comparable.
        description = func.unaccent(func.coalesce(ClientModel.description, ""))
        similarity = func.word_similarity(query, description)
        return type_coerce(similarity, Float).label("description_score")

    def _every_word_matches(
        self,
        *,
        query: ColumnElement[str],
        field: ColumnElement[str],
        min_score: ClientMatchScore,
    ) -> ColumnElement[bool]:
        word = func.regexp_split_to_table(func.btrim(query), r"\s+").column_valued("word")
        matches = func.word_similarity(word, field) >= min_score
        every_word = select(func.bool_and(matches))
        # bool_and of no rows is NULL. A query always has a word, but the port promises a bool.
        return func.coalesce(every_word.scalar_subquery(), False)

    def _client_match_from_row(
        self, *, row: Row[ClientModel, float, float, float, bool]
    ) -> ClientMatchDTO:
        """Pick the winning field of a `_trigram_statement` row and clamp the score to 0..1.

        On a tie, priority is `NAME` > `EMAIL` > `DESCRIPTION` (Python's `max` keeps the first).
        """
        model, name_score, email_score, description_score, is_name_query = row
        field_scores = [
            (ClientMatchedFieldEnum.NAME, name_score),
            (ClientMatchedFieldEnum.EMAIL, email_score),
            (ClientMatchedFieldEnum.DESCRIPTION, description_score),
        ]
        matched_field, score = max(field_scores, key=itemgetter(1))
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
