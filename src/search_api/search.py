import textwrap
from collections import defaultdict
from dataclasses import dataclass
from uuid import UUID

from diwire import Injected

from search_api.database import ChunkRow
from search_api.documents import passage
from search_api.embedder import Embedder
from search_api.repositories import ClientRepository, DocumentRepository
from search_api.reranker import Reranker
from search_api.schemas import Client, SearchHit, SearchHitDocument

# A search returns at most this many clients and this many documents.
MAX_CLIENTS = 10
MAX_DOCUMENTS = 10
# Each of the two document retrievers returns this many chunks.
CHUNKS_PER_RETRIEVER = 20
# The usual constant of reciprocal rank fusion.
RRF_K = 60
# Documents below this reranker score are not a match. bge-reranker-base gives a utility
# bill about 0.25 for "address proof", a passport 0.008, and a nonsense query 0.000.
MIN_RERANK_SCORE = 0.1
SNIPPET_SIZE = 300


def fuse(*, ranked_lists: list[list[ChunkRow]]) -> list[ChunkRow]:
    """Merge ranked chunk lists into one list: the best chunk of every document, best first.

    Reciprocal rank fusion: a chunk gets 1 / (RRF_K + rank) from every list that contains it.
    So a chunk that both retrievers find ranks above a chunk that only one of them finds, and
    the scores of the two retrievers never need to be compared.
    """
    scores: dict[UUID, float] = defaultdict(float)
    chunks: dict[UUID, ChunkRow] = {}
    for ranked_chunks in ranked_lists:
        for rank, chunk in enumerate(ranked_chunks, start=1):
            scores[chunk.id] += 1 / (RRF_K + rank)
            chunks[chunk.id] = chunk

    best_chunk_of_document: dict[UUID, ChunkRow] = {}
    for chunk in sorted(chunks.values(), key=lambda chunk: scores[chunk.id], reverse=True):
        best_chunk_of_document.setdefault(chunk.document_id, chunk)
    return list(best_chunk_of_document.values())


@dataclass(kw_only=True, slots=True)
class Search:
    """Find clients and documents for a free-text query."""

    _clients: Injected[ClientRepository]
    _documents: Injected[DocumentRepository]
    _embedder: Injected[Embedder]
    _reranker: Injected[Reranker]

    async def execute(self, *, query: str) -> list[SearchHit]:
        """Return the matching clients and documents in one list, best first."""
        hits = [
            *await self._search_clients(query=query),
            *await self._search_documents(query=query),
        ]
        return sorted(hits, key=lambda hit: hit.score, reverse=True)

    async def _search_clients(self, *, query: str) -> list[SearchHit]:
        """Find clients by name, email, or description. The score is the trigram similarity."""
        matches = await self._clients.search(query=query, limit=MAX_CLIENTS)
        return [
            SearchHit(
                type="client",
                score=similarity,
                client=Client.model_validate(client),
                document=None,
            )
            for client, similarity in matches
        ]

    async def _search_documents(self, *, query: str) -> list[SearchHit]:
        """Find documents by their words or by their meaning. The score is the reranker score.

        1. Two retrievers find chunks: full-text search by words, vector search by meaning.
        2. Rank fusion merges the two lists and keeps the best chunk of every document.
        3. The reranker scores the top documents against the query. Weak ones are dropped.
        """
        full_text_chunks = await self._documents.search_by_full_text(
            query=query,
            limit=CHUNKS_PER_RETRIEVER,
        )
        vector_chunks = await self._documents.search_by_vector(
            embedding=await self._embedder.embed_query(text=query),
            limit=CHUNKS_PER_RETRIEVER,
        )
        chunks = fuse(ranked_lists=[full_text_chunks, vector_chunks])[:MAX_DOCUMENTS]
        if not chunks:
            return []

        scores = await self._reranker.rerank(
            query=query,
            passages=[
                passage(
                    title=chunk.document.title,
                    summary=chunk.document.summary,
                    chunk=chunk.content,
                )
                for chunk in chunks
            ],
        )
        return [
            self._document_hit(chunk=chunk, score=score)
            for chunk, score in zip(chunks, scores, strict=True)
            if score >= MIN_RERANK_SCORE
        ]

    def _document_hit(self, *, chunk: ChunkRow, score: float) -> SearchHit:
        document = chunk.document
        return SearchHit(
            type="document",
            score=score,
            client=Client.model_validate(document.client),
            document=SearchHitDocument(
                id=document.id,
                title=document.title,
                summary=document.summary,
                snippet=textwrap.shorten(chunk.content, width=SNIPPET_SIZE, placeholder="..."),
                created_at=document.created_at,
            ),
        )
