import math
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.clients.infrastructure.postgres.document_chunk_model import (
    EMBEDDING_DIMENSIONS,
)
from search_api.core.clients.infrastructure.postgres.document_chunk_repository import (
    PostgresDocumentChunkRepository,
)
from search_api.core.clients.infrastructure.postgres.document_repository import (
    PostgresDocumentRepository,
)
from search_api.core.shared.field_types import Embedding
from search_api.core.shared.transactions.transaction_factory import TransactionFactory


def _vector(*, weights: dict[int, float]) -> Embedding:
    """Return a 384-dimension unit vector with the given weights on the given axes."""
    length = math.sqrt(sum(weight * weight for weight in weights.values()))
    return tuple(weights.get(axis, 0.0) / length for axis in range(EMBEDDING_DIMENSIONS))


async def _add_chunks(
    *,
    transaction_factory: TransactionFactory,
    contents_and_embeddings: list[tuple[str, Embedding]],
) -> list[UUID]:
    """Store one client, one document, and one chunk per (content, embedding). Return chunk IDs."""
    client = ClientEntity(id=uuid4(), first_name="John", last_name="Doe", email="j@x.com")
    document = DocumentEntity(
        id=uuid4(),
        client_id=client.id,
        title="Notes",
        content="\n\n".join(content for content, _ in contents_and_embeddings),
        summary=None,
        created_at=datetime(2026, 3, 14, 9, 30, tzinfo=UTC),
    )
    chunks = [
        DocumentChunkEntity(
            id=uuid4(),
            document_id=document.id,
            client_id=client.id,
            chunk_index=chunk_index,
            content=content,
            embedding=embedding,
            embedding_model="fake-embedding-model",
        )
        for chunk_index, (content, embedding) in enumerate(contents_and_embeddings)
    ]
    async with transaction_factory.begin() as transaction:
        await PostgresClientRepository().add(client=client, transaction=transaction)
        await PostgresDocumentRepository().add(document=document, transaction=transaction)
        await PostgresDocumentChunkRepository().add_many(chunks=chunks, transaction=transaction)
    return [chunk.id for chunk in chunks]


class TestPostgresDocumentChunkRepositorySearch:
    async def test_keyword_search_ors_the_query_words_and_ranks_more_matches_first(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        both_words, one_word, no_word = await _add_chunks(
            transaction_factory=transaction_factory,
            contents_and_embeddings=[
                ("Proof of address: utility bills.", _vector(weights={0: 1.0})),
                ("Billing address: 12 Baker Street.", _vector(weights={0: 1.0})),
                ("Portfolio of equities and bonds.", _vector(weights={0: 1.0})),
            ],
        )

        async with transaction_factory.begin() as transaction:
            matches = await PostgresDocumentChunkRepository().search_by_keywords(
                text="address proof",
                limit=10,
                transaction=transaction,
            )

        assert [match.chunk_id for match in matches] == [both_words, one_word]
        assert no_word not in [match.chunk_id for match in matches]
        assert matches[0].score > matches[1].score > 0

    @pytest.mark.parametrize(
        "text",
        [pytest.param("the of and", id="only-stop-words"), pytest.param("!!!", id="no-words")],
    )
    async def test_keyword_search_without_lexemes_finds_nothing(
        self,
        transaction_factory: TransactionFactory,
        text: str,
    ) -> None:
        await _add_chunks(
            transaction_factory=transaction_factory,
            contents_and_embeddings=[("The proof of the address.", _vector(weights={0: 1.0}))],
        )

        async with transaction_factory.begin() as transaction:
            matches = await PostgresDocumentChunkRepository().search_by_keywords(
                text=text,
                limit=10,
                transaction=transaction,
            )

        assert matches == []

    async def test_embedding_search_orders_by_cosine_similarity(
        self,
        transaction_factory: TransactionFactory,
    ) -> None:
        far, close, closest = await _add_chunks(
            transaction_factory=transaction_factory,
            contents_and_embeddings=[
                ("Far.", _vector(weights={1: 1.0})),
                ("Close.", _vector(weights={0: 0.6, 1: 0.8})),
                ("Closest.", _vector(weights={0: 1.0})),
            ],
        )

        async with transaction_factory.begin() as transaction:
            matches = await PostgresDocumentChunkRepository().search_by_embedding(
                embedding=_vector(weights={0: 1.0}),
                limit=2,
                transaction=transaction,
            )

        assert [match.chunk_id for match in matches] == [closest, close]
        assert [match.score for match in matches] == pytest.approx([1.0, 0.6], abs=1e-6)
        assert far not in [match.chunk_id for match in matches]
