from dataclasses import dataclass
from datetime import datetime

from search_api.foundation.entity import Entity


@dataclass(frozen=True, kw_only=True, slots=True)
class DocumentEntity(Entity):
    """A document that belongs to a client.

    Example:
        DocumentEntity(id="d1", client_id="c1", title="Bill", content="...", created_at=now)
    """

    id: str
    client_id: str
    title: str
    content: str
    created_at: datetime
