"""Data transfer object representing a stored client document."""

from dataclasses import dataclass
from typing import Self

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.field_types import (
    ClientId,
    CreatedAt,
    DocumentContent,
    DocumentId,
    DocumentSummary,
    DocumentTitle,
)
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentDTO(DTO):
    """Document data returned by `AddClientDocumentUseCase` and `GetClientDocumentUseCase`."""

    id: DocumentId
    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent
    summary: DocumentSummary
    created_at: CreatedAt

    @classmethod
    def from_entity(cls, *, entity: DocumentEntity) -> Self:
        """Build the DTO from a document entity."""
        return cls(
            id=entity.id,
            client_id=entity.client_id,
            title=entity.title,
            content=entity.content,
            summary=entity.summary,
            created_at=entity.created_at,
        )
