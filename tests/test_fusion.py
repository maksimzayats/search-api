from uuid import UUID, uuid4

from search_api.database import ChunkRow
from search_api.search import fuse


def _chunk(*, document_id: UUID | None = None) -> ChunkRow:
    return ChunkRow(id=uuid4(), document_id=document_id or uuid4(), content="...", embedding=[])


class TestFuse:
    def test_a_document_in_both_lists_ranks_above_the_first_of_one_list(self) -> None:
        in_both = _chunk()
        full_text_only = _chunk()
        vector_only = _chunk()

        fused = fuse(ranked_lists=[[full_text_only, in_both], [vector_only, in_both]])

        assert fused == [in_both, full_text_only, vector_only]

    def test_a_document_counts_once_per_list_and_keeps_its_best_chunk(self) -> None:
        long_document_id = uuid4()
        best_chunk = _chunk(document_id=long_document_id)
        other_chunk = _chunk(document_id=long_document_id)
        short_document = _chunk()

        fused = fuse(ranked_lists=[[best_chunk, other_chunk, short_document], []])

        assert fused == [best_chunk, short_document]

    def test_different_chunks_of_one_document_in_the_two_lists_add_up(self) -> None:
        document_id = uuid4()
        full_text_chunk = _chunk(document_id=document_id)
        vector_chunk = _chunk(document_id=document_id)
        full_text_first = _chunk()
        vector_first = _chunk()

        fused = fuse(
            ranked_lists=[[full_text_first, full_text_chunk], [vector_first, vector_chunk]],
        )

        assert fused == [full_text_chunk, full_text_first, vector_first]

    def test_equal_scores_keep_the_order_of_the_first_list(self) -> None:
        full_text_first = _chunk()
        vector_first = _chunk()

        fused = fuse(ranked_lists=[[full_text_first], [vector_first]])

        assert fused == [full_text_first, vector_first]

    def test_empty_lists_give_no_documents(self) -> None:
        fused = fuse(ranked_lists=[[], []])

        assert fused == []
