from search_api.core.clients.services.chunking_service import CHUNK_MAX_CHARS, ChunkingService


def _sentence(*, number: int) -> str:
    """Return a sentence of exactly 100 characters that names its number."""
    text = f"Sentence {number:03d} talks about the client portfolio"
    return text + "x" * (99 - len(text)) + "."


def test_short_text_is_one_chunk(
    chunking_service: ChunkingService,
) -> None:
    text = "Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."

    chunks = chunking_service.split(text=text)

    assert chunks == [text]


def test_blank_text_gives_no_chunks(
    chunking_service: ChunkingService,
) -> None:
    chunks = chunking_service.split(text=" \n\n \t ")

    assert chunks == []


def test_whitespace_inside_a_paragraph_is_normalized(
    chunking_service: ChunkingService,
) -> None:
    text = "  Line one\nline   two.\n\n\n  Second paragraph.  "

    chunks = chunking_service.split(text=text)

    assert chunks == ["Line one line two.\n\nSecond paragraph."]


def test_splits_on_paragraph_borders_first(
    chunking_service: ChunkingService,
) -> None:
    first = "A" * 700
    second = "B" * 700

    chunks = chunking_service.split(text=f"{first}\n\n{second}")

    assert chunks == [first, second]


def test_long_paragraph_splits_on_sentence_borders(
    chunking_service: ChunkingService,
) -> None:
    sentences = [_sentence(number=number) for number in range(30)]
    text = " ".join(sentences)

    chunks = chunking_service.split(text=text)

    assert len(chunks) > 1
    assert all(len(chunk) <= CHUNK_MAX_CHARS for chunk in chunks)
    for chunk in chunks:
        assert chunk.startswith("Sentence ")
        assert chunk.endswith(".")


def test_next_chunk_repeats_the_last_sentence_that_fits_the_overlap(
    chunking_service: ChunkingService,
) -> None:
    sentences = [_sentence(number=number) for number in range(30)]
    text = " ".join(sentences)

    chunks = chunking_service.split(text=text)

    # 11 sentences of 100 characters and 10 spaces fill 1110 of the 1200 characters. Two
    # sentences (201 characters) do not fit into the 200-character overlap, one does.
    assert chunks[0] == " ".join(sentences[0:11])
    assert chunks[1] == " ".join(sentences[10:21])
    assert chunks[2] == " ".join(sentences[20:30])


def test_every_sentence_appears_in_some_chunk(
    chunking_service: ChunkingService,
) -> None:
    sentences = [_sentence(number=number) for number in range(50)]
    text = " ".join(sentences)

    chunks = chunking_service.split(text=text)

    assert all(any(sentence in chunk for chunk in chunks) for sentence in sentences)


def test_sentence_longer_than_a_chunk_splits_on_words(
    chunking_service: ChunkingService,
) -> None:
    text = " ".join(["word"] * 600)

    chunks = chunking_service.split(text=text)

    assert len(chunks) > 1
    assert all(len(chunk) <= CHUNK_MAX_CHARS for chunk in chunks)
    assert all(set(chunk.split(" ")) == {"word"} for chunk in chunks)


def test_text_without_whitespace_is_cut_at_the_limit(
    chunking_service: ChunkingService,
) -> None:
    text = "x" * (CHUNK_MAX_CHARS * 2 + 10)

    chunks = chunking_service.split(text=text)

    assert [len(chunk) for chunk in chunks] == [CHUNK_MAX_CHARS, CHUNK_MAX_CHARS, 10]
