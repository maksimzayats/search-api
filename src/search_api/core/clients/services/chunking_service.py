import re
from dataclasses import dataclass

from search_api.core.clients.field_types import ChunkContent, DocumentContent
from search_api.foundation.dto import DTO
from search_api.foundation.service import Service

# A chunk has at most this many characters. About 300 tokens: the embedding model reads up to
# 512 tokens, and the title and summary go in front of every chunk.
CHUNK_MAX_CHARS = 1200
# A chunk repeats at most this many characters from the end of the previous chunk (whole
# sentences only), so a fact on a chunk border appears in one chunk complete.
CHUNK_OVERLAP_CHARS = 200

PARAGRAPH_BORDER = re.compile(r"\n\s*\n")
SENTENCE_BORDER = re.compile(r"(?<=[.!?])\s+")
WHITESPACE = re.compile(r"\s+")
PARAGRAPH_SEPARATOR = "\n\n"
SENTENCE_SEPARATOR = " "


@dataclass(frozen=True, kw_only=True, slots=True)
class TextPieceDTO(DTO):
    """A paragraph, a sentence, or a part of a very long sentence. Chunks are made of pieces."""

    text: str
    starts_paragraph: bool


@dataclass(kw_only=True, slots=True)
class ChunkingService(Service):
    """Split a document's text into overlapping chunks of about 1200 characters.

    Pure logic, no I/O. Borders, in order of preference: paragraphs (blank lines), sentences
    (after `.`, `!`, or `?`), words. A text without any whitespace is cut at the character limit.
    """

    def split(self, *, text: DocumentContent) -> list[ChunkContent]:
        """Return the chunks of the text, in order. A blank text gives no chunks."""
        pieces = self._pieces(text=text)
        chunks: list[ChunkContent] = []
        current: list[TextPieceDTO] = []
        for piece in pieces:
            if current and self._length(pieces=[*current, piece]) > CHUNK_MAX_CHARS:
                chunks.append(self._join(pieces=current))
                current = self._overlap(pieces=current)
                if self._length(pieces=[*current, piece]) > CHUNK_MAX_CHARS:
                    current = []
            current.append(piece)
        if current:
            chunks.append(self._join(pieces=current))
        return chunks

    def _pieces(self, *, text: str) -> list[TextPieceDTO]:
        """Return the pieces of the text. Every piece has at most CHUNK_MAX_CHARS characters."""
        pieces: list[TextPieceDTO] = []
        for paragraph in PARAGRAPH_BORDER.split(text):
            normalized = WHITESPACE.sub(" ", paragraph).strip()
            if not normalized:
                continue
            parts = self._parts(paragraph=normalized)
            pieces.append(TextPieceDTO(text=parts[0], starts_paragraph=True))
            pieces += [TextPieceDTO(text=part, starts_paragraph=False) for part in parts[1:]]
        return pieces

    def _parts(self, *, paragraph: str) -> list[str]:
        """Return the paragraph whole if it is short enough, else its sentences."""
        if len(paragraph) <= CHUNK_MAX_CHARS:
            return [paragraph]
        parts: list[str] = []
        for sentence in SENTENCE_BORDER.split(paragraph):
            if len(sentence) <= CHUNK_MAX_CHARS:
                parts.append(sentence)
            else:
                parts += self._split_long_sentence(sentence=sentence)
        return parts

    def _split_long_sentence(self, *, sentence: str) -> list[str]:
        """Split a sentence longer than CHUNK_MAX_CHARS at word borders, or at the limit."""
        parts: list[str] = []
        current = ""
        for word in sentence.split(" "):
            candidate = f"{current} {word}" if current else word
            if len(candidate) <= CHUNK_MAX_CHARS:
                current = candidate
                continue
            if current:
                parts.append(current)
            rest = word
            while len(rest) > CHUNK_MAX_CHARS:
                parts.append(rest[:CHUNK_MAX_CHARS])
                rest = rest[CHUNK_MAX_CHARS:]
            current = rest
        if current:
            parts.append(current)
        return parts

    def _overlap(self, *, pieces: list[TextPieceDTO]) -> list[TextPieceDTO]:
        """Return the last pieces that together fit into CHUNK_OVERLAP_CHARS."""
        overlap: list[TextPieceDTO] = []
        for piece in reversed(pieces):
            if self._length(pieces=[piece, *overlap]) > CHUNK_OVERLAP_CHARS:
                break
            overlap.insert(0, piece)
        return overlap

    def _join(self, *, pieces: list[TextPieceDTO]) -> ChunkContent:
        """Join pieces: paragraphs with a blank line, sentences with a space."""
        text = pieces[0].text
        for piece in pieces[1:]:
            separator = PARAGRAPH_SEPARATOR if piece.starts_paragraph else SENTENCE_SEPARATOR
            text += separator + piece.text
        return text

    def _length(self, *, pieces: list[TextPieceDTO]) -> int:
        """Return the length of the joined pieces."""
        return len(self._join(pieces=pieces)) if pieces else 0
