"""Document preview payload embedded inside document search hits."""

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
    """The document of a document hit, with a ~300-char snippet of its best chunk.

    Omits full `content` so search results stay fast to render; callers can
    `GET /clients/{id}/documents/{document_id}` for the full text.
    """

    id: DocumentId
    title: DocumentTitle
    created_at: CreatedAt
    summary: DocumentSummary
    snippet: Snippet
