from dataclasses import dataclass

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.clients.field_types import DocumentChunkId, DocumentId
from search_api.core.search.dtos.fused_document_dto import FusedDocumentDTO
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.foundation.service import Service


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
        ranked_lists: dict[SearchRetrieverEnum, list[DocumentChunkMatchDTO]],
        k: int,
        limit: int,
    ) -> list[FusedDocumentDTO]:
        """Return at most `limit` documents, best first.

        `ranked_lists` maps each active retriever to its chunks, best first. An active
        retriever with an empty list still counts for the score normalization.
        """
        chunks: dict[DocumentChunkId, DocumentChunkMatchDTO] = {}
        chunk_scores: dict[DocumentChunkId, float] = {}
        document_chunk_ids: dict[DocumentId, list[DocumentChunkId]] = {}
        document_scores: dict[DocumentId, float] = {}
        document_retrievers: dict[DocumentId, list[SearchRetrieverEnum]] = {}

        for retriever, ranked_chunks in ranked_lists.items():
            documents_in_list: set[DocumentId] = set()
            for chunk_rank, chunk in enumerate(ranked_chunks, start=1):
                chunks.setdefault(chunk.chunk_id, chunk)
                chunk_scores[chunk.chunk_id] = chunk_scores.get(chunk.chunk_id, 0.0) + 1 / (
                    k + chunk_rank
                )
                chunk_ids = document_chunk_ids.setdefault(chunk.document_id, [])
                if chunk.chunk_id not in chunk_ids:
                    chunk_ids.append(chunk.chunk_id)

                if chunk.document_id in documents_in_list:
                    continue  # Only the best chunk of a document counts in each list.
                documents_in_list.add(chunk.document_id)
                document_rank = len(documents_in_list)
                document_scores[chunk.document_id] = document_scores.get(
                    chunk.document_id,
                    0.0,
                ) + 1 / (k + document_rank)
                document_retrievers.setdefault(chunk.document_id, []).append(retriever)

        # Rank 1 in every active list. Dividing by it maps scores to 0..1.
        max_score = len(ranked_lists) / (k + 1)
        # sorted() is stable: on a tie the document seen first stays first.
        ranked_document_ids = sorted(
            document_scores,
            key=lambda document_id: document_scores[document_id],
            reverse=True,
        )
        fused: list[FusedDocumentDTO] = []
        for document_id in ranked_document_ids[:limit]:
            best_chunk_id = max(
                document_chunk_ids[document_id],
                key=lambda chunk_id: chunk_scores[chunk_id],
            )
            best_chunk = chunks[best_chunk_id]
            rrf_score = document_scores[document_id]
            fused.append(
                FusedDocumentDTO(
                    document_id=document_id,
                    client_id=best_chunk.client_id,
                    best_chunk=best_chunk,
                    rrf_score=rrf_score,
                    score=min(1.0, rrf_score / max_score),
                    matched_by=tuple(document_retrievers[document_id]),
                ),
            )
        return fused
