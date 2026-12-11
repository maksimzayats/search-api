"""Compact client projection embedded inside every search hit."""

from dataclasses import dataclass
from typing import Self

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientId, Email, FirstName, LastName
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class SearchHitClientDTO(DTO):
    """The client of a search hit: the matched client, or the owner of a matched document.

    Carries only identity fields (`id`, `first_name`, `last_name`, `email`) so search
    responses stay compact; callers can `GET /clients/{id}` for full notes and social links.

    Example:
        `SearchHitClientDTO(id=john_id, first_name="John", last_name="Doe",
        email="john.doe@neviswealth.com")`.
    """

    id: ClientId
    first_name: FirstName
    last_name: LastName
    email: Email

    @classmethod
    def from_entity(cls, *, entity: ClientEntity) -> Self:
        """Project a full `ClientEntity` down to its compact search-hit fields.

        Example:
            `ClientEntity(id=john_id, ..., description="...", social_links=(...))` ->
            `SearchHitClientDTO(id=john_id, first_name="John", last_name="Doe", email=...)`.
        """
        return cls(
            id=entity.id,
            first_name=entity.first_name,
            last_name=entity.last_name,
            email=entity.email,
        )
