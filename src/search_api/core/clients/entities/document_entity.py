from dataclasses import dataclass

from search_api.core.clients.field_types import (
    ClientId,
    CreatedAt,
    DocumentContent,
    DocumentId,
    DocumentTitle,
)
from search_api.foundation.entity import Entity


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentEntity(Entity):
    """A document that belongs to a client.

    Example:
        DocumentEntity(id=uuid4(), client_id=client_id, title="Bill", content="...", created_at=now)
    """

    id: DocumentId
    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent
    created_at: CreatedAt
