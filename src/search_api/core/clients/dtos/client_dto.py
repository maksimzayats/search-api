from dataclasses import dataclass
from typing import Self

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class ClientDTO(DTO):
    """Client data returned by use cases.

    Example:
        ClientDTO.from_entity(client_entity)
    """

    id: str
    first_name: str
    last_name: str
    email: str
    description: str | None
    social_links: tuple[str, ...]

    @classmethod
    def from_entity(cls, entity: ClientEntity) -> Self:
        """Build the DTO from a client entity."""
        return cls(
            id=entity.id,
            first_name=entity.first_name,
            last_name=entity.last_name,
            email=entity.email,
            description=entity.description,
            social_links=entity.social_links,
        )
