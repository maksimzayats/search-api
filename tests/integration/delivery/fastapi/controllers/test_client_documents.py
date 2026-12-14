import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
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
from search_api.core.clients.infrastructure.postgres.document_chunk_model import (
    EMBEDDING_DIMENSIONS,
    DocumentChunkModel,
)
from search_api.core.shared.field_types import Embedding, EmbeddingModelName, EmbeddingText
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.infrastructure.postgres.transaction import postgres_session
from tests._support.api_client_factory import ApiClientFactory
from tests._support.stored_data import StoredData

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


@pytest.fixture
def embedding_gateway(container: Container) -> FakeEmbeddingGateway:
    gateway = FakeEmbeddingGateway()
    container.add_instance(gateway, provides=EmbeddingGateway)
    return gateway


@pytest.fixture
def summary_gateway(container: Container) -> FakeSummaryGateway:
    gateway = FakeSummaryGateway(summary=SUMMARY)
    container.add_instance(gateway, provides=SummaryGateway)
    return gateway


@pytest.fixture
def no_summary(container: Container) -> None:
    container.add_instance(FakeSummaryGateway(summary=None), provides=SummaryGateway)


TEST_API_KEY = "sk-ant-test-key-never-logged"


@pytest.fixture
async def unreachable_anthropic(container: Container) -> AsyncIterator[None]:
    container.add_instance(AnthropicSettings.model_construct(api_key=SecretStr(TEST_API_KEY)))
    async with AsyncAnthropic(
        api_key=TEST_API_KEY, base_url="http://127.0.0.1:9", max_retries=0
    ) as sdk:
        container.add_instance(sdk, provides=AnthropicClient)
        yield


def _fake_vector(*, text: str) -> Embedding:
    """Return a vector that depends only on the text. Multiples of 1/8 survive float4 exactly."""
    seed = sum(text.encode())
    return tuple(((seed + position) % 8) / 8 for position in range(EMBEDDING_DIMENSIONS))


async def _add_document(
    *,
    client: ClientEntity,
    stored_data: StoredData,
) -> DocumentEntity:
    document = DocumentEntity(
        id=uuid4(),
        client_id=client.id,
        title=TITLE,
        content=SHORT_CONTENT,
        summary=SUMMARY,
        created_at=datetime(2026, 3, 14, 9, 30, tzinfo=UTC),
    )
    async with stored_data.transaction_factory.begin() as transaction:
        await stored_data.documents.add(document=document, transaction=transaction)
    return document


async def _stored_document(
    *,
    document_id: UUID,
    stored_data: StoredData,
) -> DocumentEntity | None:
    async with stored_data.transaction_factory.begin() as transaction:
        return await stored_data.documents.get(
            document_id=document_id,
            transaction=transaction,
        )


async def _stored_chunks(
    *,
    document_id: UUID,
    stored_data: StoredData,
) -> list[DocumentChunkModel]:
    statement = (
        select(DocumentChunkModel)
        .where(DocumentChunkModel.document_id == document_id)
        .order_by(DocumentChunkModel.chunk_index)
    )
    async with stored_data.transaction_factory.begin() as transaction:
        result = await postgres_session(transaction=transaction).scalars(statement)
        return list(result)


@pytest.mark.usefixtures("summary_gateway")
async def test_stores_document_summary_and_embedded_chunks(
    stored_data: StoredData,
    embedding_gateway: FakeEmbeddingGateway,
    api_client_factory: ApiClientFactory,
) -> None:
    client = await stored_data.add_client()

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
        stored_data=stored_data,
    )
    assert document is not None
    assert (document.client_id, document.title, document.summary) == (
        client.id,
        TITLE,
        SUMMARY,
    )
    # Each paragraph is one chunk: two paragraphs do not fit into one chunk, and the
    # overlap (at most 200 characters, whole sentences) is too short for a sentence here.
    expected_contents = [paragraph.strip() for paragraph in LONG_CONTENT.split("\n\n")]
    chunks = await _stored_chunks(
        document_id=document_id,
        stored_data=stored_data,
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


@pytest.mark.usefixtures("no_summary")
async def test_stores_document_without_summary_when_gateway_returns_none(
    stored_data: StoredData,
    embedding_gateway: FakeEmbeddingGateway,
    api_client_factory: ApiClientFactory,
) -> None:
    client = await stored_data.add_client()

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
        stored_data=stored_data,
    )
    assert document is not None
    assert document.summary is None
    chunks = await _stored_chunks(
        document_id=document_id,
        stored_data=stored_data,
    )
    assert [chunk.content for chunk in chunks] == [SHORT_CONTENT]
    assert embedding_gateway.received_texts == [f"{TITLE}\n\n{SHORT_CONTENT}"]


@pytest.mark.parametrize(
    "env_contents",
    [
        pytest.param("", id="missing-key"),
        pytest.param("TEST_ANTHROPIC_API_KEY=\n", id="blank-key"),
    ],
)
@pytest.mark.usefixtures("embedding_gateway")
async def test_skips_anthropic_without_api_key(
    stored_data: StoredData,
    container: Container,
    api_client_factory: ApiClientFactory,
    tmp_path: Path,
    env_contents: str,
) -> None:
    client = await stored_data.add_client()
    # Isolate the key from the developer's shell and .env. The real client raises if opened.
    env_file = tmp_path / ".env"
    env_file.write_text(env_contents, encoding="utf-8")
    # Mypy sees the model fields only, without the BaseSettings source options.
    settings = AnthropicSettings(  # type: ignore[call-arg]
        _env_file=env_file, _env_prefix="TEST_", _env_prefix_target="all"
    )
    assert settings.api_key is None
    container.add_instance(settings)

    async with api_client_factory.create() as api_client:
        response = await api_client.post(
            f"/clients/{client.id}/documents",
            json={"title": TITLE, "content": SHORT_CONTENT},
        )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["summary"] is None


@pytest.mark.usefixtures("embedding_gateway", "unreachable_anthropic")
async def test_summary_is_null_when_anthropic_api_fails(
    stored_data: StoredData,
    api_client_factory: ApiClientFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = await stored_data.add_client()
    caplog.set_level(logging.WARNING)

    async with api_client_factory.create() as api_client:
        response = await api_client.post(
            f"/clients/{client.id}/documents",
            json={"title": TITLE, "content": SHORT_CONTENT},
        )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["summary"] is None
    assert "Document summary failed: APIConnectionError" in caplog.text
    assert TEST_API_KEY not in caplog.text


async def test_unknown_client_returns_404_before_summary_and_embeddings(
    embedding_gateway: FakeEmbeddingGateway,
    summary_gateway: FakeSummaryGateway,
    api_client_factory: ApiClientFactory,
) -> None:
    async with api_client_factory.create() as api_client:
        response = await api_client.post(
            f"/clients/{uuid4()}/documents",
            json={"title": TITLE, "content": SHORT_CONTENT},
        )

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert summary_gateway.received_titles == []
    assert embedding_gateway.received_texts == []


@pytest.mark.usefixtures("embedding_gateway", "summary_gateway")
async def test_location_header_points_to_the_new_document(
    stored_data: StoredData,
    api_client_factory: ApiClientFactory,
) -> None:
    client = await stored_data.add_client()

    async with api_client_factory.create() as api_client:
        created = await api_client.post(
            f"/clients/{client.id}/documents",
            json={"title": TITLE, "content": SHORT_CONTENT},
        )
        fetched = await api_client.get(created.headers["location"])

    assert created.status_code == status.HTTP_201_CREATED
    assert created.headers["location"] == (f"/clients/{client.id}/documents/{created.json()['id']}")
    assert fetched.status_code == status.HTTP_200_OK
    assert fetched.json() == created.json()


@pytest.mark.parametrize(
    ("title", "content"),
    [
        pytest.param(TITLE, "", id="empty"),
        pytest.param(TITLE, " \n\t ", id="whitespace-only"),
        pytest.param(TITLE, "Bill\nOctober\x00scan", id="nul-in-content"),
        pytest.param("Utility\x00bill", SHORT_CONTENT, id="nul-in-title"),
    ],
)
@pytest.mark.usefixtures("embedding_gateway")
async def test_invalid_document_returns_422_before_summary_and_embeddings(
    stored_data: StoredData,
    summary_gateway: FakeSummaryGateway,
    api_client_factory: ApiClientFactory,
    title: str,
    content: str,
) -> None:
    client = await stored_data.add_client()

    async with api_client_factory.create() as api_client:
        response = await api_client.post(
            f"/clients/{client.id}/documents",
            json={"title": title, "content": content},
        )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert summary_gateway.received_titles == []


@pytest.mark.usefixtures("embedding_gateway", "summary_gateway")
async def test_content_keeps_surrounding_whitespace(
    stored_data: StoredData,
    api_client_factory: ApiClientFactory,
) -> None:
    client = await stored_data.add_client()

    async with api_client_factory.create() as api_client:
        response = await api_client.post(
            f"/clients/{client.id}/documents",
            json={"title": TITLE, "content": f"  {SHORT_CONTENT}\n"},
        )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["content"] == f"  {SHORT_CONTENT}\n"


async def test_malformed_client_id_returns_422(
    api_client_factory: ApiClientFactory,
) -> None:
    async with api_client_factory.create() as api_client:
        response = await api_client.post(
            "/clients/not-a-uuid/documents",
            json={"title": "Utility bill", "content": "..."},
        )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


async def test_returns_the_document_with_its_summary(
    stored_data: StoredData,
    api_client_factory: ApiClientFactory,
) -> None:
    client = await stored_data.add_client()
    document = await _add_document(client=client, stored_data=stored_data)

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
    stored_data: StoredData,
    api_client_factory: ApiClientFactory,
) -> None:
    client = await stored_data.add_client()

    async with api_client_factory.create() as api_client:
        response = await api_client.get(f"/clients/{client.id}/documents/{uuid4()}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {"detail": "Document not found."}


async def test_document_of_another_client_returns_404(
    stored_data: StoredData,
    api_client_factory: ApiClientFactory,
) -> None:
    owner = await stored_data.add_client()
    document = await _add_document(client=owner, stored_data=stored_data)
    other = await stored_data.add_client(
        first_name="Maria",
        last_name="Garcia",
        email="maria.garcia@example.com",
    )

    async with api_client_factory.create() as api_client:
        response = await api_client.get(f"/clients/{other.id}/documents/{document.id}")

    assert response.status_code == status.HTTP_404_NOT_FOUND


async def test_unknown_client_returns_404(
    api_client_factory: ApiClientFactory,
) -> None:
    async with api_client_factory.create() as api_client:
        response = await api_client.get(f"/clients/{uuid4()}/documents/{uuid4()}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
