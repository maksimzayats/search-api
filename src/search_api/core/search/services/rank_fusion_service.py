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

    Reciprocal rank fusion: a document gets 1 / (k + rank) from every list that contains it,
    where rank is the position of the document in that list (1 = best). Its chunks count
    once per list, at the rank of its best chunk. A document that two retrievers find gets
    two terms, so it ranks above a document that only one retriever finds at the same rank.

    The best chunk of a document is its chunk with the highest chunk-level RRF score (same
    formula, per chunk). On a tie the chunk seen first wins. Pure: no I/O.
    """

    def fuse(
        self,
        *,
        ranked_lists: RankedChunkLists,
        k: int,
        limit: int,
    ) -> list[FusedDocumentDTO]:
        """Return at most `limit` documents, best first.

        `ranked_lists` maps each active retriever to its chunks, best first. An active
        retriever with an empty list still counts for the score normalization.
        """
        document_scores: dict[DocumentId, RrfScore] = defaultdict(float)
        matched_by: dict[DocumentId, list[SearchRetrieverEnum]] = defaultdict(list)
        for retriever, ranked_chunks in ranked_lists.items():
            # dict.fromkeys keeps the first chunk of each document: its best chunk in the list.
            ranked_document_ids = dict.fromkeys(chunk.document_id for chunk in ranked_chunks)
            for rank, document_id in enumerate(ranked_document_ids, start=1):
                document_scores[document_id] += self._reciprocal_rank(k=k, rank=rank)
                matched_by[document_id].append(retriever)

        best_chunks = self._best_chunks(ranked_lists=ranked_lists, k=k)
        # Rank 1 in every active list. Dividing by it maps scores to 0..1.
        max_score = len(ranked_lists) * self._reciprocal_rank(k=k, rank=1)
        # sorted() is stable: on a tie the document seen first stays first.
        best_document_ids = sorted(document_scores, key=document_scores.__getitem__, reverse=True)
        return [
            FusedDocumentDTO(
                document_id=document_id,
                client_id=best_chunks[document_id].client_id,
                best_chunk=best_chunks[document_id],
                rrf_score=document_scores[document_id],
                normalized_rrf_score=min(1.0, document_scores[document_id] / max_score),
                matched_by=tuple(matched_by[document_id]),
            )
            for document_id in best_document_ids[:limit]
        ]

    def _best_chunks(
        self,
        *,
        ranked_lists: RankedChunkLists,
        k: int,
    ) -> dict[DocumentId, DocumentChunkMatchDTO]:
        """Return the chunk with the highest chunk-level RRF score of every document."""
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
        """Return the RRF term of one list for an item at `rank` (1 = best)."""
        return 1 / (k + rank)
