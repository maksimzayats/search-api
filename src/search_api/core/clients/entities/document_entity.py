"""Domain entity for a document uploaded to a client's profile."""

from dataclasses import dataclass

from search_api.core.clients.field_types import (
    ClientId,
    CreatedAt,
    DocumentContent,
    DocumentId,
    DocumentSummary,
    DocumentTitle,
)
from search_api.foundation.entity import Entity


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentEntity(Entity):
    """A document that belongs to a client, with its optional LLM summary.

    Example:
        `DocumentEntity(id=..., client_id=..., title="Scan 2026-11-03",
        content="Electricity bill from Iberdrola...",
        summary="October 2026 electricity bill; usable as proof of address.",
        created_at=datetime(2026, 11, 3, 10, 0, tzinfo=UTC))`.
    """

    id: DocumentId
    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent
    summary: DocumentSummary
    created_at: CreatedAt
