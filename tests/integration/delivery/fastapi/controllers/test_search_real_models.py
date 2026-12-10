from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from diwire import Container
from fastapi import status

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.clients.infrastructure.postgres.document_chunk_repository import (
    PostgresDocumentChunkRepository,
)
from search_api.core.clients.infrastructure.postgres.document_repository import (
    PostgresDocumentRepository,
)
from search_api.core.clients.services.document_passage_service import DocumentPassageService
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.infrastructure.fastembed.embedding_gateway import (
    FastembedEmbeddingGateway,
)
from search_api.core.shared.infrastructure.fastembed.embedding_model import (
    FastembedEmbeddingModelResource,
)
from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from tests._support.api_client_factory import ApiClientFactory
from tests._support.fixed_provider import FixedProvider

# (title, summary, content). Summaries are hand-written in the style of the summary prompt.
DOCUMENTS = [
    (
        "Utility bill, March 2026",
        (
            "Electricity bill from British Gas for 12 Baker Street, London, for March 2026; "
            "usable as proof of address."
        ),
        (
            "British Gas. Electricity bill. Account holder: John Doe. Supply address: 12 Baker "
            "Street, London NW1 6XE. Billing period: 1-31 March 2026. Amount due: 84.20 GBP."
        ),
    ),
    (
        "Portfolio review 2026",
        (
            "Annual review of the client's investment portfolio; shows asset allocation and "
            "returns, needed for the risk profile."
        ),
        (
            "The portfolio holds 60% equities and 40% bonds. Return this year: 6.1%. "
            "We recommend no change to the allocation."
        ),
    ),
    (
        "Meeting notes, January",
        "Notes from a client meeting about retirement plans; useful for financial planning.",
        "John plans to retire in 2030 and wants a steady income. He asked about annuities.",
    ),
]


@pytest.fixture
async def embedding_gateway() -> AsyncIterator[FastembedEmbeddingGateway]:
    """Return the real embedding gateway, to store real chunk embeddings in the arrange step."""
    async with FastembedEmbeddingModelResource(
        _settings=FastembedSettings.model_construct(),
    ) as model:
        yield FastembedEmbeddingGateway(_model=FixedProvider(value_to_provide=model))


@pytest.fixture
async def john_with_documents(
    transaction_factory: TransactionFactory,
    embedding_gateway: FastembedEmbeddingGateway,
) -> ClientEntity:
    """Store John Doe and the DOCUMENTS, each as one chunk embedded like the ingest does."""
    client = ClientEntity(
        id=uuid4(),
        first_name="John",
        last_name="Doe",
        email="john.doe@neviswealth.com",
    )
    embeddings = await embedding_gateway.embed_passages(
        texts=[
            DocumentPassageService().build(title=title, summary=summary, chunk=content)
            for title, summary, content in DOCUMENTS
        ],
    )
    async with transaction_factory.begin() as transaction:
        await PostgresClientRepository().add(client=client, transaction=transaction)
        for (title, summary, content), embedding in zip(DOCUMENTS, embeddings, strict=True):
            document = DocumentEntity(
                id=uuid4(),
                client_id=client.id,
                title=title,
                content=content,
                summary=summary,
                created_at=datetime(2026, 3, 14, 9, 30, tzinfo=UTC),
            )
            await PostgresDocumentRepository().add(document=document, transaction=transaction)
            await PostgresDocumentChunkRepository().add_many(
                chunks=[
                    DocumentChunkEntity(
                        id=uuid4(),
                        document_id=document.id,
                        client_id=client.id,
                        chunk_index=0,
                        content=content,
                        embedding=embedding,
                        embedding_model=embedding_gateway.model_name(),
                    ),
                ],
                transaction=transaction,
            )
    return client


@pytest.mark.slow
class TestSearchWithRealModels:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            pytest.param(
                "address proof",
                [("document", "Utility bill, March 2026")],
                id="address-proof",
            ),
            pytest.param("NevisWealth", [("client", None)], id="neviswealth"),
            pytest.param("xqzv blorf", [], id="nonsense"),
        ],
    )
    async def test_search(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        john_with_documents: ClientEntity,
        text: str,
        expected: list[tuple[str, str | None]],
    ) -> None:
        del john_with_documents  # Arranged by the fixture: John Doe and three documents.
        container.add_instance(SearchSettings.model_construct())

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": text})

        assert response.status_code == status.HTTP_200_OK
        hits = response.json()
        assert [
            (hit["type"], hit["document"]["title"] if hit["document"] else None) for hit in hits
        ] == expected
