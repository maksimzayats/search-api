from search_api.chunking import CHUNK_SIZE, split_into_chunks


def _sentence(*, word: str, length: int) -> str:
    """Return a sentence of exactly `length` characters: the word repeated, then a period."""
    repeated = " ".join([word] * length)
    return repeated[: length - 1].rstrip() + "."


class TestSplitIntoChunks:
    def test_short_text_is_one_chunk(self) -> None:
        chunks = split_into_chunks(text="Electricity bill. Amount due: 84.20 GBP.")

        assert chunks == ["Electricity bill. Amount due: 84.20 GBP."]

    def test_blank_text_gives_no_chunks(self) -> None:
        chunks = split_into_chunks(text=" \n\t ")

        assert chunks == []

    def test_whitespace_becomes_single_spaces(self) -> None:
        chunks = split_into_chunks(text="First  line.\n\nSecond\tline.")

        assert chunks == ["First line. Second line."]

    def test_long_text_splits_between_sentences(self) -> None:
        first = _sentence(word="alpha", length=700)
        second = _sentence(word="beta", length=700)

        chunks = split_into_chunks(text=f"{first} {second}")

        assert chunks == [first, second]

    def test_a_chunk_takes_as_many_sentences_as_fit(self) -> None:
        first = _sentence(word="alpha", length=600)
        second = _sentence(word="beta", length=599)
        third = _sentence(word="gamma", length=100)

        chunks = split_into_chunks(text=f"{first} {second} {third}")

        assert chunks == [f"{first} {second}", third]
        assert len(chunks[0]) == CHUNK_SIZE

    def test_sentence_longer_than_a_chunk_splits_between_words(self) -> None:
        sentence = _sentence(word="alpha", length=3000)

        chunks = split_into_chunks(text=sentence)

        assert " ".join(chunks) == sentence
        assert all(len(chunk) <= CHUNK_SIZE for chunk in chunks)

    def test_text_without_spaces_is_cut_at_the_chunk_size(self) -> None:
        chunks = split_into_chunks(text="x" * 3000)

        assert [len(chunk) for chunk in chunks] == [CHUNK_SIZE, CHUNK_SIZE, 600]
