from uuid import UUID, uuid4

from search_api.database import ChunkRow
from search_api.search import fuse


def _chunk(*, document_id: UUID) -> ChunkRow:
    return ChunkRow(id=uuid4(), document_id=document_id, content="...", embedding=[])


class TestFuse:
    def test_chunk_in_both_lists_ranks_above_the_first_of_one_list(self) -> None:
        in_both = _chunk(document_id=uuid4())
        full_text_only = _chunk(document_id=uuid4())
        vector_only = _chunk(document_id=uuid4())

        fused = fuse(ranked_lists=[[full_text_only, in_both], [vector_only, in_both]])

        assert fused == [in_both, full_text_only, vector_only]

    def test_keeps_only_the_best_chunk_of_a_document(self) -> None:
        document_id = uuid4()
        best_chunk = _chunk(document_id=document_id)
        other_chunk = _chunk(document_id=document_id)

        fused = fuse(ranked_lists=[[best_chunk, other_chunk], [other_chunk, best_chunk]])

        assert fused == [best_chunk]

    def test_equal_scores_keep_the_order_of_the_first_list(self) -> None:
        full_text_first = _chunk(document_id=uuid4())
        vector_first = _chunk(document_id=uuid4())

        fused = fuse(ranked_lists=[[full_text_first], [vector_first]])

        assert fused == [full_text_first, vector_first]

    def test_empty_lists_give_no_chunks(self) -> None:
        fused = fuse(ranked_lists=[[], []])

        assert fused == []
