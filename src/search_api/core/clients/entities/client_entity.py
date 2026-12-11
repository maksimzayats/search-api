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
    """An advisor's client stored in Postgres and searched by trigram similarity.

    Example:
        `ClientEntity(id=UUID("8d0c1a52-..."), first_name="John", last_name="Doe",
        email="john.doe@neviswealth.com", description="Retired engineer.",
        social_links=("https://www.linkedin.com/in/johndoe",))`.
    """

    id: ClientId
    first_name: FirstName
    last_name: LastName
    email: Email
    description: ClientDescription | None = None
    social_links: SocialLinks = ()
