"""Data transfer object representing a client returned by use cases."""

from dataclasses import dataclass
from typing import Self

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import (
    ClientDescription,
    ClientId,
    Email,
    FirstName,
    LastName,
    SocialLinks,
)
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class ClientDTO(DTO):
    """Client data returned by `CreateClientUseCase` and `GetClientUseCase`."""

    id: ClientId
    first_name: FirstName
    last_name: LastName
    email: Email
    description: ClientDescription | None
    social_links: SocialLinks

    @classmethod
    def from_entity(cls, *, entity: ClientEntity) -> Self:
        """Build the DTO from a client entity."""
        return cls(
            id=entity.id,
            first_name=entity.first_name,
            last_name=entity.last_name,
            email=entity.email,
            description=entity.description,
            social_links=entity.social_links,
        )
