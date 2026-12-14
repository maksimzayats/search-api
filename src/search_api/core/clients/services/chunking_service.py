"""Pure text chunker that splits documents into overlapping ~1200-character passages."""

import re
import textwrap
from dataclasses import dataclass

from search_api.core.clients.field_types import ChunkContent, DocumentContent
from search_api.foundation.dto import DTO
from search_api.foundation.service import Service

# A chunk has at most this many characters. About 300 tokens: the embedding model reads up to
# 512 tokens, and the title and summary go in front of every chunk.
CHUNK_MAX_CHARS = 1200
# Repeat whole pieces to keep context for facts that span a chunk boundary.
CHUNK_OVERLAP_CHARS = 200

PARAGRAPH_BORDER = re.compile(r"\n\s*\n")
SENTENCE_BORDER = re.compile(r"(?<=[.!?])\s+")
WHITESPACE = re.compile(r"\s+")
PARAGRAPH_SEPARATOR = "\n\n"
SENTENCE_SEPARATOR = " "


@dataclass(frozen=True, kw_only=True, slots=True)
class TextPieceDTO(DTO):
    """A paragraph, a sentence, or a part of a very long sentence. Chunks are made of pieces.

    `starts_paragraph` preserves blank-line breaks when pieces are joined back into a chunk.
    """

    text: str
    starts_paragraph: bool


@dataclass(kw_only=True, slots=True)
class ChunkingService(Service):
    """Split a document's text into overlapping chunks of about 1200 characters.

    Keep paragraphs whole where possible. Split oversized paragraphs at sentence
    boundaries, then at words, and finally at the character limit.
    """

    def split(self, *, text: DocumentContent) -> list[ChunkContent]:
        """Return the chunks of the text, in order. A blank text gives no chunks."""
        pieces = self._split_into_pieces(text=text)
        return self._pack_chunks(pieces=pieces)

    def _split_into_pieces(self, *, text: str) -> list[TextPieceDTO]:
        """Break text into pieces, each <= `CHUNK_MAX_CHARS`, normalizing intra-paragraph space."""
        pieces: list[TextPieceDTO] = []
        for paragraph in PARAGRAPH_BORDER.split(text):
            normalized = WHITESPACE.sub(" ", paragraph).strip()
            if not normalized:
                continue
            segments = self._split_paragraph(paragraph=normalized)
            for index, segment in enumerate(segments):
                piece = TextPieceDTO(text=segment, starts_paragraph=index == 0)
                pieces.append(piece)
        return pieces

    def _split_paragraph(self, *, paragraph: str) -> list[str]:
        """Return the paragraph whole if it is short enough, else split into sentences."""
        if len(paragraph) <= CHUNK_MAX_CHARS:
            return [paragraph]
        segments: list[str] = []
        for sentence in SENTENCE_BORDER.split(paragraph):
            segments += self._split_long_sentence(sentence=sentence)
        return segments

    def _split_long_sentence(self, *, sentence: str) -> list[str]:
        """Return the sentence whole if it is short enough, else cut at word borders.

        A word longer than `CHUNK_MAX_CHARS` (for example a raw base64 string) is cut at the
        limit. Hyphens stay intact so account numbers or IBANs are not split mid-token.
        """
        if len(sentence) <= CHUNK_MAX_CHARS:
            return [sentence]
        return textwrap.wrap(
            sentence,
            width=CHUNK_MAX_CHARS,
            break_long_words=True,
            break_on_hyphens=False,
        )

    def _pack_chunks(self, *, pieces: list[TextPieceDTO]) -> list[ChunkContent]:
        chunks: list[ChunkContent] = []
        current: list[TextPieceDTO] = []
        for piece in pieces:
            if current and not self._fits(pieces=[*current, piece], limit=CHUNK_MAX_CHARS):
                chunks.append(self._join(pieces=current))
                current = self._overlap(pieces=current, next_piece=piece)
            current.append(piece)
        if current:
            chunks.append(self._join(pieces=current))
        return chunks

    def _overlap(
        self,
        *,
        pieces: list[TextPieceDTO],
        next_piece: TextPieceDTO,
    ) -> list[TextPieceDTO]:
        """Return the trailing pieces from the finished chunk to repeat in the next chunk.

        Walks backward while pieces fit inside `CHUNK_OVERLAP_CHARS` (200 chars). Drops the
        overlap completely if repeating it would push `next_piece` over `CHUNK_MAX_CHARS`.
        """
        overlap: list[TextPieceDTO] = []
        for piece in reversed(pieces):
            if not self._fits(pieces=[piece, *overlap], limit=CHUNK_OVERLAP_CHARS):
                break
            overlap.insert(0, piece)
        if not self._fits(pieces=[*overlap, next_piece], limit=CHUNK_MAX_CHARS):
            return []
        return overlap

    def _fits(self, *, pieces: list[TextPieceDTO], limit: int) -> bool:
        """Return True if the joined pieces have at most `limit` characters."""
        return len(self._join(pieces=pieces)) <= limit

    def _join(self, *, pieces: list[TextPieceDTO]) -> ChunkContent:
        """Join pieces: paragraphs with a blank line, sentences with a space."""
        text = pieces[0].text
        for piece in pieces[1:]:
            separator = PARAGRAPH_SEPARATOR if piece.starts_paragraph else SENTENCE_SEPARATOR
            text += separator + piece.text
        return text
