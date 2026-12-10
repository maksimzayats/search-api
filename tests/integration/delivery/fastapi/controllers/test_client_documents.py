import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from anthropic import AsyncAnthropic
from diwire import Container
from fastapi import status
from pydantic import SecretStr
from sqlalchemy import select

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.field_types import DocumentContent, DocumentSummary, DocumentTitle
from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.clients.infrastructure.anthropic.anthropic_client import AnthropicClient
from search_api.core.clients.infrastructure.anthropic.anthropic_settings import AnthropicSettings
from search_api.core.clients.infrastructure.postgres.client_repository import (
    PostgresClientRepository,
)
from search_api.core.clients.infrastructure.postgres.document_chunk_model import (
    EMBEDDING_DIMENSIONS,
    DocumentChunkModel,
)
from search_api.core.clients.infrastructure.postgres.document_model import DocumentModel
from search_api.core.clients.infrastructure.postgres.document_repository import (
    PostgresDocumentRepository,
)
from search_api.core.clients.services.chunking_service import ChunkingService
from search_api.core.shared.field_types import Embedding, EmbeddingModelName, EmbeddingText
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from tests._support.api_client_factory import ApiClientFactory

TITLE = "Utility bill, March 2026"
SUMMARY = "Electricity bill for a London flat; usable as proof of address."
SHORT_CONTENT = "Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."
# Three paragraphs of about 700 characters: two do not fit into one 1200-character chunk.
LONG_CONTENT = "\n\n".join(
    f"Paragraph {number}. " + "Electricity used at 12 Baker Street, London. " * 15
    for number in range(3)
)


@dataclass(kw_only=True, slots=True)
class FakeSummaryGateway(SummaryGateway):
    summary: DocumentSummary
    received_titles: list[DocumentTitle] = field(default_factory=list)

    async def summarize(
        self,
        *,
        title: DocumentTitle,
        content: DocumentContent,
    ) -> DocumentSummary:
        del content
        self.received_titles.append(title)
        return self.summary


@dataclass(kw_only=True, slots=True)
class FakeEmbeddingGateway(EmbeddingGateway):
    received_texts: list[EmbeddingText] = field(default_factory=list)

    async def warm_up(self) -> None:
        return None

    def model_name(self) -> EmbeddingModelName:
        return "fake-embedding-model"

    async def embed_passages(self, *, texts: list[EmbeddingText]) -> list[Embedding]:
        self.received_texts.extend(texts)
        return [_fake_vector(text=text) for text in texts]

    async def embed_query(self, *, text: EmbeddingText) -> Embedding:
        return _fake_vector(text=text)


def _fake_vector(*, text: str) -> Embedding:
    """Return a vector that depends only on the text. Multiples of 1/8 survive float4 exactly."""
    seed = sum(text.encode())
    return tuple(((seed + position) % 8) / 8 for position in range(EMBEDDING_DIMENSIONS))


async def _add_client(*, transaction_factory: TransactionFactory) -> ClientEntity:
    client = ClientEntity(id=uuid4(), first_name="John", last_name="Doe", email="j@x.com")
    async with transaction_factory.begin() as transaction:
        await PostgresClientRepository().add(client=client, transaction=transaction)
    return client


async def _add_document(
    *,
    client: ClientEntity,
    transaction_factory: TransactionFactory,
) -> DocumentEntity:
    document = DocumentEntity(
        id=uuid4(),
        client_id=client.id,
        title=TITLE,
        content=SHORT_CONTENT,
        summary=SUMMARY,
        created_at=datetime(2026, 3, 14, 9, 30, tzinfo=UTC),
    )
    async with transaction_factory.begin() as transaction:
        await PostgresDocumentRepository().add(document=document, transaction=transaction)
    return document


async def _stored_document(
    *,
    document_id: UUID,
    transaction_factory: TransactionFactory,
) -> DocumentModel | None:
    async with transaction_factory.begin() as transaction:
        return await postgres_session(transaction=transaction).get(DocumentModel, document_id)


async def _stored_chunks(
    *,
    document_id: UUID,
    transaction_factory: TransactionFactory,
) -> list[DocumentChunkModel]:
    statement = (
        select(DocumentChunkModel)
        .where(DocumentChunkModel.document_id == document_id)
        .order_by(DocumentChunkModel.chunk_index)
    )
    async with transaction_factory.begin() as transaction:
        result = await postgres_session(transaction=transaction).scalars(statement)
        return list(result)


class TestAddClientDocument:
    async def test_stores_document_summary_and_embedded_chunks(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)
        summary_gateway = FakeSummaryGateway(summary=SUMMARY)
        embedding_gateway = FakeEmbeddingGateway()
        container.add_instance(summary_gateway, provides=SummaryGateway)
        container.add_instance(embedding_gateway, provides=EmbeddingGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": TITLE, "content": LONG_CONTENT},
            )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["summary"] == SUMMARY
        document_id = UUID(response.json()["id"])
        document = await _stored_document(
            document_id=document_id,
            transaction_factory=transaction_factory,
        )
        assert document is not None
        assert (document.client_id, document.title, document.summary) == (
            client.id,
            TITLE,
            SUMMARY,
        )
        expected_contents = ChunkingService().split(text=LONG_CONTENT)
        assert len(expected_contents) == 3  # noqa: PLR2004
        chunks = await _stored_chunks(
            document_id=document_id,
            transaction_factory=transaction_factory,
        )
        assert [chunk.chunk_index for chunk in chunks] == [0, 1, 2]
        assert [chunk.content for chunk in chunks] == expected_contents
        assert {chunk.client_id for chunk in chunks} == {client.id}
        assert {chunk.embedding_model for chunk in chunks} == {"fake-embedding-model"}
        assert embedding_gateway.received_texts == [
            f"{TITLE}\n\n{SUMMARY}\n\n{content}" for content in expected_contents
        ]
        assert [tuple(float(value) for value in chunk.embedding) for chunk in chunks] == [
            _fake_vector(text=text) for text in embedding_gateway.received_texts
        ]

    async def test_stores_document_without_summary_when_gateway_returns_none(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)
        embedding_gateway = FakeEmbeddingGateway()
        container.add_instance(FakeSummaryGateway(summary=None), provides=SummaryGateway)
        container.add_instance(embedding_gateway, provides=EmbeddingGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": TITLE, "content": SHORT_CONTENT},
            )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["summary"] is None
        document_id = UUID(response.json()["id"])
        document = await _stored_document(
            document_id=document_id,
            transaction_factory=transaction_factory,
        )
        assert document is not None
        assert document.summary is None
        chunks = await _stored_chunks(
            document_id=document_id,
            transaction_factory=transaction_factory,
        )
        assert [chunk.content for chunk in chunks] == [SHORT_CONTENT]
        assert embedding_gateway.received_texts == [f"{TITLE}\n\n{SHORT_CONTENT}"]

    async def test_summary_is_null_without_anthropic_api_key(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)
        container.add_instance(AnthropicSettings.model_construct(api_key=None))
        container.add_instance(FakeEmbeddingGateway(), provides=EmbeddingGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": TITLE, "content": SHORT_CONTENT},
            )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["summary"] is None

    async def test_summary_is_null_when_anthropic_api_fails(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)
        api_key = "sk-ant-test-key-never-logged"
        container.add_instance(AnthropicSettings.model_construct(api_key=SecretStr(api_key)))
        container.add_instance(FakeEmbeddingGateway(), provides=EmbeddingGateway)
        caplog.set_level(logging.WARNING)

        # Port 9 (discard) refuses connections: every request fails with a connection error.
        # The SDK context manager closes the client even if the request fails.
        async with AsyncAnthropic(
            api_key=api_key,
            base_url="http://127.0.0.1:9",
            max_retries=0,
        ) as unreachable_client:
            container.add_instance(unreachable_client, provides=AnthropicClient)
            async with api_client_factory.create() as api_client:
                response = await api_client.post(
                    f"/clients/{client.id}/documents",
                    json={"title": TITLE, "content": SHORT_CONTENT},
                )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["summary"] is None
        assert "Document summary failed: APIConnectionError" in caplog.text
        assert api_key not in caplog.text

    async def test_unknown_client_returns_404_before_summary_and_embeddings(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
    ) -> None:
        summary_gateway = FakeSummaryGateway(summary=SUMMARY)
        embedding_gateway = FakeEmbeddingGateway()
        container.add_instance(summary_gateway, provides=SummaryGateway)
        container.add_instance(embedding_gateway, provides=EmbeddingGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                f"/clients/{uuid4()}/documents",
                json={"title": TITLE, "content": SHORT_CONTENT},
            )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert summary_gateway.received_titles == []
        assert embedding_gateway.received_texts == []

    async def test_location_header_points_to_the_new_document(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)
        container.add_instance(FakeSummaryGateway(summary=SUMMARY), provides=SummaryGateway)
        container.add_instance(FakeEmbeddingGateway(), provides=EmbeddingGateway)

        async with api_client_factory.create() as api_client:
            created = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": TITLE, "content": SHORT_CONTENT},
            )
            fetched = await api_client.get(created.headers["location"])

        assert created.status_code == status.HTTP_201_CREATED
        assert created.headers["location"] == (
            f"/clients/{client.id}/documents/{created.json()['id']}"
        )
        assert fetched.status_code == status.HTTP_200_OK
        assert fetched.json() == created.json()

    @pytest.mark.parametrize(
        "content",
        [
            pytest.param("", id="empty"),
            pytest.param(" \n\t ", id="whitespace-only"),
        ],
    )
    async def test_blank_content_returns_422_before_summary_and_embeddings(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
        content: str,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)
        summary_gateway = FakeSummaryGateway(summary=SUMMARY)
        container.add_instance(summary_gateway, provides=SummaryGateway)
        container.add_instance(FakeEmbeddingGateway(), provides=EmbeddingGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": TITLE, "content": content},
            )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert summary_gateway.received_titles == []

    async def test_content_keeps_surrounding_whitespace(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)
        container.add_instance(FakeSummaryGateway(summary=SUMMARY), provides=SummaryGateway)
        container.add_instance(FakeEmbeddingGateway(), provides=EmbeddingGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": TITLE, "content": f"  {SHORT_CONTENT}\n"},
            )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["content"] == f"  {SHORT_CONTENT}\n"


class TestGetClientDocument:
    async def test_returns_the_document_with_its_summary(
        self,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)
        document = await _add_document(client=client, transaction_factory=transaction_factory)

        async with api_client_factory.create() as api_client:
            response = await api_client.get(f"/clients/{client.id}/documents/{document.id}")

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {
            "id": str(document.id),
            "client_id": str(client.id),
            "title": TITLE,
            "content": SHORT_CONTENT,
            "summary": SUMMARY,
            "created_at": "2026-03-14T09:30:00Z",
        }

    async def test_unknown_document_returns_404(
        self,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        client = await _add_client(transaction_factory=transaction_factory)

        async with api_client_factory.create() as api_client:
            response = await api_client.get(f"/clients/{client.id}/documents/{uuid4()}")

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json() == {"detail": "Document not found."}

    async def test_document_of_another_client_returns_404(
        self,
        api_client_factory: ApiClientFactory,
        transaction_factory: TransactionFactory,
    ) -> None:
        owner = await _add_client(transaction_factory=transaction_factory)
        document = await _add_document(client=owner, transaction_factory=transaction_factory)
        other = ClientEntity(id=uuid4(), first_name="Maria", last_name="Garcia", email="m@x.com")
        async with transaction_factory.begin() as transaction:
            await PostgresClientRepository().add(client=other, transaction=transaction)

        async with api_client_factory.create() as api_client:
            response = await api_client.get(f"/clients/{other.id}/documents/{document.id}")

        assert response.status_code == status.HTTP_404_NOT_FOUND

    async def test_unknown_client_returns_404(
        self,
        api_client_factory: ApiClientFactory,
    ) -> None:
        async with api_client_factory.create() as api_client:
            response = await api_client.get(f"/clients/{uuid4()}/documents/{uuid4()}")

        assert response.status_code == status.HTTP_404_NOT_FOUND
