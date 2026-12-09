from dataclasses import dataclass

from search_api.core.clients.field_types import (
    CreatedAt,
    DocumentId,
    DocumentSummary,
    DocumentTitle,
)
from search_api.core.search.field_types import Snippet
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchHitDocumentDTO(DTO):
    """The document of a document hit, with a snippet of its best chunk."""

    id: DocumentId
    title: DocumentTitle
    created_at: CreatedAt
    summary: DocumentSummary
    snippet: Snippet
