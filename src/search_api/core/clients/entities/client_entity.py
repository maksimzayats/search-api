"""Domain entity for a wealth advisor's client."""

from dataclasses import dataclass

from search_api.core.clients.field_types import (
    ClientDescription,
    ClientId,
    Email,
    FirstName,
    LastName,
    SocialLinks,
)
from search_api.foundation.entity import Entity


@dataclass(frozen=True, kw_only=True, slots=True)
class ClientEntity(Entity):
    """An advisor's client stored in Postgres and searched by trigram similarity."""

    id: ClientId
    first_name: FirstName
    last_name: LastName
    email: Email
    description: ClientDescription | None = None
    social_links: SocialLinks = ()
