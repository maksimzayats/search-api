import re
import textwrap

# About 300 tokens. The embedding model reads at most 512, and the title and the summary go
# in front of every chunk.
CHUNK_SIZE = 1200

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def split_into_chunks(*, text: str) -> list[str]:
    """Split a text into chunks of at most CHUNK_SIZE characters, made of whole sentences."""
    chunks: list[str] = []
    sentences: list[str] = []  # The sentences of the chunk that is being filled.
    for sentence in _sentences(text=text):
        if sentences and len(" ".join([*sentences, sentence])) > CHUNK_SIZE:
            chunks.append(" ".join(sentences))
            sentences = []
        sentences.append(sentence)
    if sentences:
        chunks.append(" ".join(sentences))
    return chunks


def _sentences(*, text: str) -> list[str]:
    """Return the sentences of the text. A sentence longer than a chunk is cut at word borders."""
    one_line = " ".join(text.split())
    return [
        part
        for sentence in SENTENCE_END.split(one_line)
        for part in textwrap.wrap(sentence, width=CHUNK_SIZE)
    ]
