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
    """A paragraph, a sentence, or a part of a very long sentence. Chunks are made of pieces.

    `starts_paragraph` preserves blank-line breaks when pieces are joined back into a chunk.

    Example:
        A paragraph of up to 1200 characters is one piece, whatever its sentences:
        `[TextPieceDTO(text="Sent 1. Sent 2.", starts_paragraph=True)]`.
        A longer paragraph gives one piece per sentence:
        `[TextPieceDTO(text="Sent 1.", starts_paragraph=True),
        TextPieceDTO(text="Sent 2.", starts_paragraph=False), ...]`.
    """

    text: str
    starts_paragraph: bool


@dataclass(kw_only=True, slots=True)
class ChunkingService(Service):
    r"""Split a document's text into overlapping chunks of about 1200 characters.

    Pure logic, no I/O. Borders, in order of preference: paragraphs (blank lines), sentences
    (after `.`, `!`, or `?`), words. A text without any whitespace is cut at the character limit.

    Example:
        Short bill `"Electricity bill for 12 Baker Street."` -> 1 chunk (unchanged).
        One 2000-char paragraph of short sentences -> `[chunk_0 (<=1200 chars), chunk_1]`
        where `chunk_1` starts by repeating the last sentences of `chunk_0`, up to 200 chars.
        Two 1000-char paragraphs -> one chunk each, with no overlap: the overlap repeats
        whole pieces only, and a 1000-char paragraph is one piece.
    """

    def split(self, *, text: DocumentContent) -> list[ChunkContent]:
        r"""Return the chunks of the text, in order. A blank text gives no chunks.

        Example:
            `split(text="Para 1 (700 chars).\n\nPara 2 (700 chars).")` ->
            `["Para 1 (700 chars).", "Para 2 (700 chars)."]` (no overlap because Para 1
            exceeds `CHUNK_OVERLAP_CHARS = 200`).
        """
        chunks: list[ChunkContent] = []
        current: list[TextPieceDTO] = []
        for piece in self._split_into_pieces(text=text):
            if current and not self._fits(pieces=[*current, piece], limit=CHUNK_MAX_CHARS):
                chunks.append(self._join(pieces=current))
                current = self._overlap(pieces=current, next_piece=piece)
            current.append(piece)
        if current:
            chunks.append(self._join(pieces=current))
        return chunks

    def _split_into_pieces(self, *, text: str) -> list[TextPieceDTO]:
        r"""Break text into pieces, each <= `CHUNK_MAX_CHARS`, normalizing intra-paragraph space.

        Example:
            `"Line 1\n  line 2.\n\nPara 2."` ->
            `[TextPieceDTO(text="Line 1 line 2.", starts_paragraph=True),
            TextPieceDTO(text="Para 2.", starts_paragraph=True)]`.
        """
        pieces: list[TextPieceDTO] = []
        for paragraph in PARAGRAPH_BORDER.split(text):
            normalized = WHITESPACE.sub(" ", paragraph).strip()
            if not normalized:
                continue
            segments = self._split_paragraph(paragraph=normalized)
            pieces.append(TextPieceDTO(text=segments[0], starts_paragraph=True))
            pieces += [
                TextPieceDTO(text=segment, starts_paragraph=False) for segment in segments[1:]
            ]
        return pieces

    def _split_paragraph(self, *, paragraph: str) -> list[str]:
        """Return the paragraph whole if it is short enough, else split into sentences.

        Example:
            600-char paragraph -> `[paragraph]`.
            1500-char paragraph `"Sent A. Sent B. ..."` -> `["Sent A.", "Sent B.", ...]`.
        """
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

        Example:
            1500-char run-on sentence -> two word-wrapped segments, each <= 1200 chars.
        """
        if len(sentence) <= CHUNK_MAX_CHARS:
            return [sentence]
        return textwrap.wrap(
            sentence,
            width=CHUNK_MAX_CHARS,
            break_long_words=True,
            break_on_hyphens=False,
        )

    def _overlap(
        self,
        *,
        pieces: list[TextPieceDTO],
        next_piece: TextPieceDTO,
    ) -> list[TextPieceDTO]:
        """Return the trailing pieces from the finished chunk to repeat in the next chunk.

        Walks backward while pieces fit inside `CHUNK_OVERLAP_CHARS` (200 chars). Drops the
        overlap completely if repeating it would push `next_piece` over `CHUNK_MAX_CHARS`.

        Example:
            Finished chunk ending in `[..., "Balance: 96.15 EUR."]` (19 chars) + short
            `next_piece` -> returns `["Balance: 96.15 EUR."]`.
        """
        overlap: list[TextPieceDTO] = []
        for piece in reversed(pieces):
            if not self._fits(pieces=[piece, *overlap], limit=CHUNK_OVERLAP_CHARS):
                break
            overlap.insert(0, piece)
        if self._fits(pieces=[*overlap, next_piece], limit=CHUNK_MAX_CHARS):
            return overlap
        return []

    def _join(self, *, pieces: list[TextPieceDTO]) -> ChunkContent:
        r"""Join pieces: paragraphs with a blank line, sentences with a space.

        Example:
            `[("Sent 1.", True), ("Sent 2.", False), ("Para 2.", True)]` ->
            `"Sent 1. Sent 2.\n\nPara 2."`.
        """
        text = pieces[0].text
        for piece in pieces[1:]:
            separator = PARAGRAPH_SEPARATOR if piece.starts_paragraph else SENTENCE_SEPARATOR
            text += separator + piece.text
        return text

    def _fits(self, *, pieces: list[TextPieceDTO], limit: int) -> bool:
        """Return True if the joined pieces have at most `limit` characters."""
        return not pieces or len(self._join(pieces=pieces)) <= limit
