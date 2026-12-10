"""Shared test helpers: the API client, fakes for the external systems, and stored data."""

import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4

import httpx2
from asgi_lifespan import LifespanManager
from diwire import Container

from search_api.api import Api
from search_api.database import ChunkRow, ClientRow, DocumentRow
from search_api.embedder import Embedder
from search_api.repositories import ClientRepository, DocumentRepository
from search_api.reranker import Reranker
from search_api.summarizer import Summarizer

EMBEDDING_SIZE = 384
CREATED_AT = datetime(2026, 3, 14, 9, 30, tzinfo=UTC)


@asynccontextmanager
async def open_api_client(*, container: Container) -> AsyncIterator[httpx2.AsyncClient]:
    """Build the app from the container, start it, and yield a client that calls it in process.

    Register fakes on the container first, then open the client around the act line:

        async with open_api_client(container=container) as api_client:
            response = await api_client.get("/search", params={"q": "address proof"})
    """
    app = container.resolve(Api).create_app()
    async with (
        LifespanManager(app) as manager,
        httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=manager.app),
            base_url="http://test",
        ) as api_client,
    ):
        yield api_client


def unit_vector(*, weights: dict[int, float]) -> list[float]:
    """Return an embedding of length 1 with the given weights on the given axes."""
    length = math.sqrt(sum(weight * weight for weight in weights.values()))
    return [weights.get(axis, 0.0) / length for axis in range(EMBEDDING_SIZE)]


def text_vector(*, text: str) -> list[float]:
    """Return an embedding that depends only on the text. Multiples of 1/8 are exact in float4."""
    seed = sum(text.encode())
    return [((seed + position) % 8) / 8 for position in range(EMBEDDING_SIZE)]


@dataclass(kw_only=True, slots=True)
class FakeSummarizer(Summarizer):
    summary: str | None = None
    received_titles: list[str] = field(default_factory=list)

    async def summarize(self, *, title: str, content: str) -> str | None:
        self.received_titles.append(title)
        return self.summary


@dataclass(kw_only=True, slots=True)
class FakeEmbedder(Embedder):
    """A passage gets `text_vector` of its text. Every query gets `query_vector`."""

    query_vector: list[float] = field(default_factory=lambda: unit_vector(weights={0: 1.0}))
    received_passages: list[str] = field(default_factory=list)

    async def embed_passages(self, *, texts: list[str]) -> list[list[float]]:
        self.received_passages.extend(texts)
        return [text_vector(text=text) for text in texts]

    async def embed_query(self, *, text: str) -> list[float]:
        return self.query_vector


@dataclass(kw_only=True, slots=True)
class FakeReranker(Reranker):
    """Scores a passage by the document title it starts with. Unknown titles score 0."""

    scores_by_title: dict[str, float] = field(default_factory=dict)
    received_passages: list[str] = field(default_factory=list)

    async def rerank(self, *, query: str, passages: list[str]) -> list[float]:
        self.received_passages.extend(passages)
        return [
            next(
                (
                    score
                    for title, score in self.scores_by_title.items()
                    if passage.startswith(title)
                ),
                0.0,
            )
            for passage in passages
        ]


async def add_client(
    *,
    clients: ClientRepository,
    first_name: str = "John",
    last_name: str = "Doe",
    email: str = "john.doe@neviswealth.com",
    description: str | None = None,
) -> ClientRow:
    """Store a client and return it. The default is John Doe."""
    client = ClientRow(
        id=uuid4(),
        first_name=first_name,
        last_name=last_name,
        email=email,
        description=description,
        social_links=[],
    )
    await clients.add(client=client)
    return client


async def add_document(  # noqa: PLR0913  One keyword per stored field reads best here.
    *,
    documents: DocumentRepository,
    client: ClientRow,
    title: str,
    summary: str | None,
    content: str,
    embedding: list[float],
) -> DocumentRow:
    """Store a document with one chunk (its whole content) that has the given embedding."""
    document = DocumentRow(
        id=uuid4(),
        client_id=client.id,
        title=title,
        content=content,
        summary=summary,
        created_at=CREATED_AT,
        chunks=[ChunkRow(id=uuid4(), content=content, embedding=embedding)],
    )
    await documents.add(document=document)
    return document
