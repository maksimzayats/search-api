"""Pure formatter that builds the text passage read by both the embedding model and reranker."""

from dataclasses import dataclass

from search_api.core.clients.field_types import (
    ChunkContent,
    DocumentPassage,
    DocumentSummary,
    DocumentTitle,
)
from search_api.foundation.service import Service

PASSAGE_SEPARATOR = "\n\n"


@dataclass(kw_only=True, slots=True)
class DocumentPassageService(Service):
    r"""Build the text that stands for one chunk in the embedding model and the reranker.

    Both models must read the exact same representation, so `AddClientDocumentUseCase` (at
    embed time) and `SearchUseCase` (at rerank time) both call this service. Including the
    summary lets a chunk match queries like `"address proof"` even when the raw chunk only
    says `"utility bill"`. Pure: no I/O.

    Example:
        `title="Scan 2026-11-03"`, `summary="Usable as proof of address."`,
        `chunk="Iberdrola bill for Serrano 41."` ->
        `"Scan 2026-11-03\n\nUsable as proof of address.\n\nIberdrola bill for Serrano 41."`
    """

    def build(
        self,
        *,
        title: DocumentTitle,
        summary: DocumentSummary,
        chunk: ChunkContent,
    ) -> DocumentPassage:
        r"""Return title, summary (if present), and chunk, separated by blank lines.

        Example:
            With `summary=None`: `title="Scan 2026-11-03"`, `chunk="Iberdrola bill."` ->
            `"Scan 2026-11-03\n\nIberdrola bill."` (missing summary is omitted cleanly).
        """
        parts = [title, summary, chunk]
        return PASSAGE_SEPARATOR.join(part for part in parts if part is not None)
