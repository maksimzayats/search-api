from datetime import UTC, datetime
from math import log
from uuid import UUID, uuid4

import pytest

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.shared.field_types import Embedding
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from tests._support.stored_data import StoredData, unit_vector


async def _add_chunks(
    *,
    stored_data: StoredData,
    contents_and_embeddings: list[tuple[str, Embedding]],
    summary: str | None = None,
    description: str | None = None,
) -> list[UUID]:
    """Store one client, one document, and one chunk per (content, embedding). Return chunk IDs."""
    client = ClientEntity(
        id=uuid4(), first_name="John", last_name="Doe", email="j@x.com", description=description
    )
    document = DocumentEntity(
        id=uuid4(),
        client_id=client.id,
        title="Notes",
        content="\n\n".join(content for content, _ in contents_and_embeddings),
        summary=summary,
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
    async with stored_data.transaction_factory.begin() as transaction:
        await stored_data.clients.add(client=client, transaction=transaction)
        await stored_data.documents.add(document=document, transaction=transaction)
        await stored_data.chunks.add_many(chunks=chunks, transaction=transaction)
    return [chunk.id for chunk in chunks]


async def test_keyword_search_ors_the_query_words_and_ranks_more_matches_first(
    chunk_repository: DocumentChunkRepository,
    stored_data: StoredData,
    transaction_factory: TransactionFactory,
) -> None:
    both_words, one_word, no_word = await _add_chunks(
        stored_data=stored_data,
        contents_and_embeddings=[
            ("Proof of address: utility bills.", unit_vector(weights={0: 1.0})),
            ("Billing address: 12 Baker Street.", unit_vector(weights={0: 1.0})),
            ("Portfolio of equities and bonds.", unit_vector(weights={0: 1.0})),
        ],
    )

    async with transaction_factory.begin() as transaction:
        matches = await chunk_repository.search_by_full_text(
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
    chunk_repository: DocumentChunkRepository,
    stored_data: StoredData,
    transaction_factory: TransactionFactory,
    text: str,
) -> None:
    await _add_chunks(
        stored_data=stored_data,
        contents_and_embeddings=[("The proof of the address.", unit_vector(weights={0: 1.0}))],
    )

    async with transaction_factory.begin() as transaction:
        matches = await chunk_repository.search_by_full_text(
            text=text,
            limit=10,
            transaction=transaction,
        )

    assert matches == []


async def test_embedding_search_orders_by_cosine_similarity(
    chunk_repository: DocumentChunkRepository,
    stored_data: StoredData,
    transaction_factory: TransactionFactory,
) -> None:
    far, close, closest = await _add_chunks(
        stored_data=stored_data,
        contents_and_embeddings=[
            ("Far.", unit_vector(weights={1: 1.0})),
            ("Close.", unit_vector(weights={0: 0.6, 1: 0.8})),
            ("Closest.", unit_vector(weights={0: 1.0})),
        ],
    )

    async with transaction_factory.begin() as transaction:
        matches = await chunk_repository.search_by_vector(
            embedding=unit_vector(weights={0: 1.0}),
            embedding_model="fake-embedding-model",
            limit=2,
            transaction=transaction,
        )

    assert [match.chunk_id for match in matches] == [closest, close]
    assert [match.score for match in matches] == pytest.approx([1.0, 0.6], abs=1e-6)
    assert far not in [match.chunk_id for match in matches]


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("notes", id="title"),
        pytest.param("residence", id="summary"),
        pytest.param("John Doe", id="owner-name"),
        pytest.param("j@x.com", id="owner-email"),
        pytest.param("sao", id="folded-owner-description"),
        pytest.param("10177.11", id="grouped-amount"),
    ],
)
async def test_full_text_search_includes_header_and_owner(
    chunk_repository: DocumentChunkRepository,
    stored_data: StoredData,
    transaction_factory: TransactionFactory,
    text: str,
) -> None:
    chunk_ids = await _add_chunks(
        stored_data=stored_data,
        contents_and_embeddings=[("Balance 10,177.11", unit_vector(weights={0: 1.0}))],
        summary="Proof of residence",
        description="Born in São Paulo",
    )

    async with transaction_factory.begin() as transaction:
        matches = await chunk_repository.search_by_full_text(
            text=text, limit=10, transaction=transaction
        )

    assert [match.chunk_id for match in matches] == chunk_ids


async def test_rare_term_outweighs_repeated_common_term(
    chunk_repository: DocumentChunkRepository,
    stored_data: StoredData,
    transaction_factory: TransactionFactory,
) -> None:
    embedding = unit_vector(weights={0: 1.0})
    rare, *_ = await _add_chunks(
        stored_data=stored_data,
        contents_and_embeddings=[
            ("Boiler repair", embedding),
            ("Payment payment payment", embedding),
            ("Payment received", embedding),
            ("Cash payment", embedding),
        ],
    )

    async with transaction_factory.begin() as transaction:
        matches = await chunk_repository.search_by_full_text(
            text="boiler payment", limit=1, transaction=transaction
        )

    assert [match.chunk_id for match in matches] == [rare]


async def test_title_counts_twice_and_description_counts_less_than_body(
    chunk_repository: DocumentChunkRepository,
    stored_data: StoredData,
    transaction_factory: TransactionFactory,
) -> None:
    await _add_chunks(
        stored_data=stored_data,
        contents_and_embeddings=[("Pension", unit_vector(weights={0: 1.0}))],
        description="Architect",
    )

    async with transaction_factory.begin() as transaction:
        title, body, description = [
            await chunk_repository.search_by_full_text(text=text, limit=1, transaction=transaction)
            for text in ("notes", "pension", "architect")
        ]

    assert title[0].score > body[0].score > description[0].score > 0


async def test_bm25_combines_occurrences_but_counts_each_matching_chunk_once(
    chunk_repository: DocumentChunkRepository,
    stored_data: StoredData,
    transaction_factory: TransactionFactory,
) -> None:
    embedding = unit_vector(weights={0: 1.0})
    repeated, short = await _add_chunks(
        stored_data=stored_data,
        contents_and_embeddings=[("Notes notes dated March", embedding), ("January", embedding)],
        summary="Notes",
        description="Notes",
    )

    async with transaction_factory.begin() as transaction:
        matches = await chunk_repository.search_by_full_text(
            text="notes notes", limit=2, transaction=transaction
        )

    # Title (2), summary (1) and description (0.25) match both chunks.
    # Distinct body lengths are 3 and 1. The longer body repeats the term twice.
    inverse_frequency = log(3 / 2.5)
    short_score = inverse_frequency * 3.25 * 2.2 / (3.25 + 1.2 * (0.25 + 0.75 / 2))
    repeated_score = inverse_frequency * 5.25 * 2.2 / (5.25 + 1.2 * (0.25 + 0.75 * 3 / 2))
    assert [match.chunk_id for match in matches] == [short, repeated]
    assert [match.score for match in matches] == pytest.approx([short_score, repeated_score])


async def test_vector_search_skips_chunks_from_a_previous_model(
    chunk_repository: DocumentChunkRepository,
    stored_data: StoredData,
    transaction_factory: TransactionFactory,
) -> None:
    embedding = unit_vector(weights={0: 1.0})
    await _add_chunks(stored_data=stored_data, contents_and_embeddings=[("Bill.", embedding)])

    async with transaction_factory.begin() as transaction:
        matches = await chunk_repository.search_by_vector(
            embedding=embedding,
            embedding_model="different-model-same-dimensions",
            limit=10,
            transaction=transaction,
        )

    assert matches == []
