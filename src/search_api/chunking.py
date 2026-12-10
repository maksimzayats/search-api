import re
import textwrap

# About 300 tokens. The embedding model reads at most 512, and the title and the summary go
# in front of every chunk.
CHUNK_SIZE = 1200

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def split_into_chunks(*, text: str) -> list[str]:
    """Split a text into chunks of at most CHUNK_SIZE characters, made of whole sentences."""
    chunks: list[str] = []
    current = ""
    for sentence in _sentences(text=text):
        if current and len(current) + 1 + len(sentence) > CHUNK_SIZE:
            chunks.append(current)
            current = ""
        current = f"{current} {sentence}".lstrip()
    if current:
        chunks.append(current)
    return chunks


def _sentences(*, text: str) -> list[str]:
    """Return the sentences of the text. A sentence longer than a chunk is cut at word borders."""
    one_line = " ".join(text.split())
    return [
        part
        for sentence in SENTENCE_END.split(one_line)
        for part in textwrap.wrap(sentence, width=CHUNK_SIZE)
    ]
