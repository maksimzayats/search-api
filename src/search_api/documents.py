from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from diwire import Injected

from search_api.chunking import split_into_chunks
from search_api.database import ChunkRow, DocumentRow
from search_api.embedder import Embedder
from search_api.repositories import ClientRepository, DocumentRepository
from search_api.summarizer import Summarizer


class ClientNotFoundError(Exception):
    """No client has this ID."""


def passage(*, title: str, summary: str | None, chunk: str) -> str:
    """Return the text that stands for one chunk in the embedding model and in the reranker.

    The summary says what the document is for ("usable as proof of address"), so a chunk
    matches queries that its own words do not contain.
    """
    return "\n\n".join(part for part in [title, summary, chunk] if part)


@dataclass(kw_only=True, slots=True)
class AddDocument:
    """Store a document for a client and make it searchable."""

    _clients: Injected[ClientRepository]
    _documents: Injected[DocumentRepository]
    _summarizer: Injected[Summarizer]
    _embedder: Injected[Embedder]

    async def execute(self, *, client_id: UUID, title: str, content: str) -> DocumentRow:
        """Summarize the document, split it into chunks, embed the chunks, and store all of it.

        Raises:
            ClientNotFoundError: If the client does not exist.

        """
        if not await self._clients.exists(client_id=client_id):
            raise ClientNotFoundError

        summary = await self._summarizer.summarize(title=title, content=content)
        chunks = split_into_chunks(text=content)
        embeddings = await self._embedder.embed_passages(
            texts=[passage(title=title, summary=summary, chunk=chunk) for chunk in chunks],
        )
        document = DocumentRow(
            id=uuid4(),
            client_id=client_id,
            title=title,
            content=content,
            summary=summary,
            created_at=datetime.now(tz=UTC),
            chunks=[
                ChunkRow(id=uuid4(), content=chunk, embedding=embedding)
                for chunk, embedding in zip(chunks, embeddings, strict=True)
            ],
        )
        await self._documents.add(document=document)
        return document
