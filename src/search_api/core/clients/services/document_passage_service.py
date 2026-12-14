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
    """Give both models the same passage.

    A summary can connect a query like "address proof" to a chunk that only
    mentions a utility bill.
    """

    def build(
        self,
        *,
        title: DocumentTitle,
        summary: DocumentSummary,
        chunk: ChunkContent,
    ) -> DocumentPassage:
        """Return title, summary (if present), and chunk, separated by blank lines."""
        parts = [title, summary, chunk]
        return PASSAGE_SEPARATOR.join(part for part in parts if part is not None)
