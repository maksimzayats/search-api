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

    Reciprocal rank fusion avoids comparing incompatible raw scores (`ts_rank_cd` vs cosine
    similarity). Each document gets `1 / (k + rank)` from every list that contains it, where
    `rank` is the 1-based position of that document's best chunk in that list. A document
    found by both retrievers gets two terms and outranks single-list winners. Pure: no I/O.

    Example (with `k=60`):
        Full-text finds `[doc_A, doc_B]`; vector finds `[doc_B, doc_C]`.
        - `doc_B`: `1/62 + 1/61 = 0.0325` (`matched_by=(FULL_TEXT, VECTOR)`) -> #1
        - `doc_A`: `1/61 = 0.0164` (`matched_by=(FULL_TEXT,)`) -> #2
        - `doc_C`: `1/62 = 0.0161` (`matched_by=(VECTOR,)`) -> #3
    """

    def fuse(
        self,
        *,
        ranked_lists: RankedChunkLists,
        k: int,
        limit: int,
    ) -> list[FusedDocumentDTO]:
        """Return at most `limit` fused documents, best first.

        `ranked_lists` maps each active retriever to its chunks, best first. An active
        retriever with an empty list still counts toward `max_score` so `normalized_rrf_score`
        reflects partial retriever agreement.

        Example:
            2 active retrievers (`k=60`): a document at rank 1 in both gets
            `rrf_score = 2/61`, `normalized_rrf_score = 1.0`. Rank 1 in only one retriever
            gets `rrf_score = 1/61`, `normalized_rrf_score = 0.5`.
        """
        document_scores: dict[DocumentId, RrfScore] = defaultdict(float)
        matched_by: dict[DocumentId, list[SearchRetrieverEnum]] = defaultdict(list)
        for retriever, ranked_chunks in ranked_lists.items():
            # dict.fromkeys keeps the first chunk of each document: its best chunk in the list.
            # This prevents a long document with many matching chunks from dominating one list.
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
        """Pick one winning chunk per document using chunk-level RRF, for snippets and reranking.

        Example:
            If `doc_A` has `chunk_0` at full-text rank 2 and vector rank 1, while `chunk_1`
            only appears at full-text rank 1, `chunk_0` wins (`1/62 + 1/61 > 1/61`). On a
            tie, the chunk seen first wins.
        """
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
