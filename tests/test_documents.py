from uuid import UUID, uuid4

import pytest
from diwire import Container
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from search_api.database import Database, DocumentRow
from search_api.embedder import Embedder
from search_api.repositories import ClientRepository
from search_api.settings import Settings
from search_api.summarizer import ClaudeSummarizer, Summarizer
from tests.support import (
    FakeEmbedder,
    FakeSummarizer,
    add_client,
    open_api_client,
    text_vector,
)

TITLE = "Utility bill, March 2026"
SUMMARY = "Electricity bill for a London flat; usable as proof of address."
CONTENT = "Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."
# Two sentences of 700 characters: together they are longer than one chunk (1200).
FIRST_LONG_SENTENCE = "The bill lists every meter reading of the year " + "x" * 652 + "."
SECOND_LONG_SENTENCE = "The client pays by direct debit every month " + "y" * 655 + "."


async def _stored_document(*, database: Database, document_id: UUID) -> DocumentRow | None:
    statement = (
        select(DocumentRow)
        .where(DocumentRow.id == document_id)
        .options(selectinload(DocumentRow.chunks))
    )
    async with database.transaction() as session:
        return await session.scalar(statement)


class TestAddDocument:
    async def test_stores_the_document_with_its_summary_and_embedded_chunks(
        self,
        container: Container,
        database: Database,
        clients: ClientRepository,
    ) -> None:
        client = await add_client(clients=clients)
        embedder = FakeEmbedder()
        container.add_instance(FakeSummarizer(summary=SUMMARY), provides=Summarizer)
        container.add_instance(embedder, provides=Embedder)
        content = f"{FIRST_LONG_SENTENCE} {SECOND_LONG_SENTENCE}"

        async with open_api_client(container=container) as api_client:
            response = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": TITLE, "content": content},
            )

        assert response.status_code == status.HTTP_201_CREATED
        body = response.json()
        assert body == {
            "id": body["id"],
            "client_id": str(client.id),
            "title": TITLE,
            "content": content,
            "summary": SUMMARY,
            "created_at": body["created_at"],
        }
        # Both models read title + summary + chunk.
        passages = [
            f"{TITLE}\n\n{SUMMARY}\n\n{FIRST_LONG_SENTENCE}",
            f"{TITLE}\n\n{SUMMARY}\n\n{SECOND_LONG_SENTENCE}",
        ]
        assert embedder.received_passages == passages
        stored = await _stored_document(database=database, document_id=UUID(body["id"]))
        assert stored is not None
        assert (stored.client_id, stored.title, stored.summary) == (client.id, TITLE, SUMMARY)
        assert {chunk.content: list(chunk.embedding) for chunk in stored.chunks} == {
            FIRST_LONG_SENTENCE: text_vector(text=passages[0]),
            SECOND_LONG_SENTENCE: text_vector(text=passages[1]),
        }

    async def test_stores_the_document_without_a_summary(
        self,
        container: Container,
        clients: ClientRepository,
    ) -> None:
        client = await add_client(clients=clients)
        embedder = FakeEmbedder()
        container.add_instance(FakeSummarizer(summary=None), provides=Summarizer)
        container.add_instance(embedder, provides=Embedder)

        async with open_api_client(container=container) as api_client:
            response = await api_client.post(
                f"/clients/{client.id}/documents",
                json={"title": TITLE, "content": CONTENT},
            )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["summary"] is None
        assert embedder.received_passages == [f"{TITLE}\n\n{CONTENT}"]

    async def test_unknown_client_returns_404_before_the_summary_and_the_embeddings(
        self,
        container: Container,
    ) -> None:
        summarizer = FakeSummarizer(summary=SUMMARY)
        embedder = FakeEmbedder()
        container.add_instance(summarizer, provides=Summarizer)
        container.add_instance(embedder, provides=Embedder)

        async with open_api_client(container=container) as api_client:
            response = await api_client.post(
                f"/clients/{uuid4()}/documents",
                json={"title": TITLE, "content": CONTENT},
            )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json() == {"detail": "Client not found."}
        assert summarizer.received_titles == []
        assert embedder.received_passages == []

    @pytest.mark.parametrize(
        ("client_id", "body"),
        [
            pytest.param(str(uuid4()), {"title": TITLE, "content": ""}, id="empty-content"),
            pytest.param(str(uuid4()), {"title": TITLE, "content": " \n\t "}, id="blank-content"),
            pytest.param(str(uuid4()), {"content": CONTENT}, id="no-title"),
            pytest.param("not-a-uuid", {"title": TITLE, "content": CONTENT}, id="bad-client-id"),
        ],
    )
    async def test_invalid_request_returns_422(
        self,
        container: Container,
        client_id: str,
        body: dict[str, str],
    ) -> None:
        async with open_api_client(container=container) as api_client:
            response = await api_client.post(f"/clients/{client_id}/documents", json=body)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


class TestClaudeSummarizer:
    async def test_without_an_api_key_the_summary_is_none(self) -> None:
        settings = Settings(database_url="unused", anthropic_api_key=None, model_cache_dir=None)
        summarizer = ClaudeSummarizer(_settings=settings)

        summary = await summarizer.summarize(title=TITLE, content=CONTENT)

        assert summary is None
