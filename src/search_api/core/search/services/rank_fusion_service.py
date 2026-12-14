"""Pure Reciprocal Rank Fusion (RRF) service merging full-text and vector chunk lists."""

from collections import defaultdict
from dataclasses import dataclass

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.field_types import DocumentChunkId, DocumentId
from search_api.core.search.dtos.fused_document_dto import FusedDocumentDTO
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import RrfScore
from search_api.foundation.service import Service

# The chunks of every active retriever, best first.
type RankedChunkLists = dict[SearchRetrieverEnum, list[DocumentChunkMatchDTO]]


@dataclass(kw_only=True, slots=True)
class RankFusionService(Service):
    """Merge ranked chunk lists of several retrievers into one document list (RRF).

    Reciprocal rank fusion avoids comparing incompatible raw scores (`BM25` vs cosine
    similarity). Each document gets `1 / (k + rank)` from every list that contains it, where
    `rank` counts distinct documents in order of first appearance. For chunks from A, A, B,
    B ranks second. Choosing the best chunk for snippets and reranking uses the original
    chunk positions.
    """

    def fuse(
        self,
        *,
        ranked_lists: RankedChunkLists,
        k: int,
        limit: int,
    ) -> list[FusedDocumentDTO]:
        """Return at most `limit` documents, best first."""
        document_scores, matched_by = self._score_documents(ranked_lists=ranked_lists, k=k)
        best_chunks = self._best_chunks(ranked_lists=ranked_lists, k=k)

        # Include empty retrievers so the normalized score reflects partial agreement.
        max_score = len(ranked_lists) * self._reciprocal_rank(k=k, rank=1)
        # Stable sort keeps the first document seen on ties.
        ranked_ids = sorted(document_scores, key=document_scores.__getitem__, reverse=True)
        documents = []
        for document_id in ranked_ids[:limit]:
            best_chunk = best_chunks[document_id]
            score = document_scores[document_id]
            document = FusedDocumentDTO(
                document_id=document_id,
                client_id=best_chunk.client_id,
                best_chunk=best_chunk,
                rrf_score=score,
                normalized_rrf_score=min(1.0, score / max_score),
                matched_by=tuple(matched_by[document_id]),
            )
            documents.append(document)
        return documents

    def _score_documents(
        self, *, ranked_lists: RankedChunkLists, k: int
    ) -> tuple[dict[DocumentId, RrfScore], dict[DocumentId, list[SearchRetrieverEnum]]]:
        document_scores: dict[DocumentId, RrfScore] = defaultdict(float)
        matched_by: dict[DocumentId, list[SearchRetrieverEnum]] = defaultdict(list)
        for retriever, ranked_chunks in ranked_lists.items():
            # Count each document once, in the order its first chunk appears.
            ranked_document_ids = dict.fromkeys(chunk.document_id for chunk in ranked_chunks)
            for rank, document_id in enumerate(ranked_document_ids, start=1):
                document_scores[document_id] += self._reciprocal_rank(k=k, rank=rank)
                matched_by[document_id].append(retriever)
        return document_scores, matched_by

    def _best_chunks(
        self,
        *,
        ranked_lists: RankedChunkLists,
        k: int,
    ) -> dict[DocumentId, DocumentChunkMatchDTO]:
        """Pick one winning chunk per document using chunk-level RRF, for snippets and reranking."""
        chunks: dict[DocumentChunkId, DocumentChunkMatchDTO] = {}
        chunk_scores: dict[DocumentChunkId, RrfScore] = defaultdict(float)
        for ranked_chunks in ranked_lists.values():
            for rank, chunk in enumerate(ranked_chunks, start=1):
                chunks.setdefault(chunk.chunk_id, chunk)
                chunk_scores[chunk.chunk_id] += self._reciprocal_rank(k=k, rank=rank)

        best_chunks: dict[DocumentId, DocumentChunkMatchDTO] = {}
        for chunk in chunks.values():  # In the order seen, so the first chunk wins a tie.
            best = best_chunks.setdefault(chunk.document_id, chunk)
            if chunk_scores[chunk.chunk_id] > chunk_scores[best.chunk_id]:
                best_chunks[chunk.document_id] = chunk
        return best_chunks

    def _reciprocal_rank(self, *, k: int, rank: int) -> RrfScore:
        """Return `1 / (k + rank)` for a 1-based position (`k=60, rank=1` -> `0.01639`)."""
        return 1 / (k + rank)
