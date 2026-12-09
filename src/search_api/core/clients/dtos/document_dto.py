from dataclasses import dataclass
from datetime import datetime
from typing import Self

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentDTO(DTO):
    """Document data returned by use cases.

    Example:
        DocumentDTO.from_entity(document_entity)
    """

    id: str
    client_id: str
    title: str
    content: str
    created_at: datetime

    @classmethod
    def from_entity(cls, entity: DocumentEntity) -> Self:
        """Build the DTO from a document entity."""
        return cls(
            id=entity.id,
            client_id=entity.client_id,
            title=entity.title,
            content=entity.content,
            created_at=entity.created_at,
        )
