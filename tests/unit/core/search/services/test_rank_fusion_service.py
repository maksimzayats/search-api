from uuid import UUID, uuid4

import pytest

from search_api.core.clients.dtos.document_chunk_match_dto import DocumentChunkMatchDTO
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.services.rank_fusion_service import RankFusionService

FULL_TEXT = SearchRetrieverEnum.FULL_TEXT
VECTOR = SearchRetrieverEnum.VECTOR
K = 60
CLIENT_ID = uuid4()


def _chunk(*, document_id: UUID, chunk_index: int = 0) -> DocumentChunkMatchDTO:
    return DocumentChunkMatchDTO(
        chunk_id=uuid4(),
        document_id=document_id,
        client_id=CLIENT_ID,
        chunk_index=chunk_index,
        content=f"Chunk {chunk_index} of {document_id}.",
        score=0.5,
    )


class TestRankFusionService:
    def test_document_found_by_both_retrievers_ranks_above_single_list_winners(self) -> None:
        both, vector_only, full_text_only = uuid4(), uuid4(), uuid4()
        both_chunk = _chunk(document_id=both)
        ranked_lists = {
            FULL_TEXT: [_chunk(document_id=full_text_only), both_chunk],
            VECTOR: [_chunk(document_id=vector_only), both_chunk],
        }

        fused = RankFusionService().fuse(ranked_lists=ranked_lists, k=K, limit=10)

        assert [document.document_id for document in fused] == [both, full_text_only, vector_only]
        assert fused[0].rrf_score == pytest.approx(2 / (K + 2))
        assert fused[1].rrf_score == pytest.approx(1 / (K + 1))
        assert fused[0].matched_by == (FULL_TEXT, VECTOR)
        assert fused[1].matched_by == (FULL_TEXT,)
        assert fused[2].matched_by == (VECTOR,)

    def test_rank_one_in_every_list_scores_one(self) -> None:
        document_id = uuid4()
        chunk = _chunk(document_id=document_id)

        fused = RankFusionService().fuse(
            ranked_lists={FULL_TEXT: [chunk], VECTOR: [chunk]},
            k=K,
            limit=10,
        )

        assert fused[0].normalized_rrf_score == 1.0

    def test_score_is_normalized_by_the_number_of_active_retrievers(self) -> None:
        document_id = uuid4()

        fused = RankFusionService().fuse(
            ranked_lists={FULL_TEXT: [], VECTOR: [_chunk(document_id=document_id)]},
            k=K,
            limit=10,
        )

        assert fused[0].normalized_rrf_score == pytest.approx(0.5)
        assert fused[0].matched_by == (VECTOR,)

    def test_chunks_of_one_document_count_once_per_list(self) -> None:
        first, second = uuid4(), uuid4()
        ranked_lists = {
            VECTOR: [
                _chunk(document_id=first, chunk_index=0),
                _chunk(document_id=first, chunk_index=1),
                _chunk(document_id=second),
            ],
        }

        fused = RankFusionService().fuse(ranked_lists=ranked_lists, k=K, limit=10)

        assert [document.document_id for document in fused] == [first, second]
        assert fused[0].rrf_score == pytest.approx(1 / (K + 1))
        assert fused[1].rrf_score == pytest.approx(1 / (K + 2))  # Rank 2 of documents, not 3.

    def test_best_chunk_is_the_chunk_with_the_highest_fused_score(self) -> None:
        document_id = uuid4()
        full_text_top = _chunk(document_id=document_id, chunk_index=0)
        found_by_both = _chunk(document_id=document_id, chunk_index=1)
        ranked_lists = {
            FULL_TEXT: [full_text_top, found_by_both],
            VECTOR: [found_by_both],
        }

        fused = RankFusionService().fuse(ranked_lists=ranked_lists, k=K, limit=10)

        assert len(fused) == 1
        assert fused[0].best_chunk == found_by_both
        assert fused[0].client_id == CLIENT_ID

    def test_keeps_only_the_limit(self) -> None:
        document_ids = [uuid4() for _ in range(5)]
        ranked_lists = {VECTOR: [_chunk(document_id=document_id) for document_id in document_ids]}

        fused = RankFusionService().fuse(ranked_lists=ranked_lists, k=K, limit=3)

        assert [document.document_id for document in fused] == document_ids[:3]

    def test_equal_scores_keep_the_order_of_first_appearance(self) -> None:
        first, second = uuid4(), uuid4()
        ranked_lists = {
            FULL_TEXT: [_chunk(document_id=first)],
            VECTOR: [_chunk(document_id=second)],
        }

        fused = RankFusionService().fuse(ranked_lists=ranked_lists, k=K, limit=10)

        assert [document.document_id for document in fused] == [first, second]
        assert fused[0].rrf_score == fused[1].rrf_score

    @pytest.mark.parametrize(
        "ranked_lists",
        [
            pytest.param({}, id="no-retrievers"),
            pytest.param({FULL_TEXT: [], VECTOR: []}, id="empty-lists"),
        ],
    )
    def test_no_chunks_give_no_documents(
        self,
        ranked_lists: dict[SearchRetrieverEnum, list[DocumentChunkMatchDTO]],
    ) -> None:
        fused = RankFusionService().fuse(ranked_lists=ranked_lists, k=K, limit=10)

        assert fused == []
