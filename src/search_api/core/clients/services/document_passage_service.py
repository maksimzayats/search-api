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
    """Builds the text that stands for one chunk in the embedding model and the reranker.

    Both models must read the same text, so both use cases build it here. The summary says
    what the document is for ("usable as proof of address"), so a chunk matches queries that
    its own words do not contain. Pure: no I/O.
    """

    def build(
        self,
        *,
        title: DocumentTitle,
        summary: DocumentSummary,
        chunk: ChunkContent,
    ) -> DocumentPassage:
        """Return title, summary (if any), and chunk, separated by blank lines."""
        parts = [title, summary, chunk]
        return PASSAGE_SEPARATOR.join(part for part in parts if part is not None)
