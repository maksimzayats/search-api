"""DTO carrying a client trigram search match with its winning field and score."""

from dataclasses import dataclass

from search_api.core.clients.entities.client_entity import ClientEntity
from search_api.core.clients.field_types import ClientMatchedField, ClientMatchScore
from search_api.foundation.dto import DTO


@dataclass(frozen=True, kw_only=True, slots=True)
class ClientMatchDTO(DTO):
    """A client that matched a search query, with the best field and its similarity."""

    client: ClientEntity
    matched_field: ClientMatchedField
    score: ClientMatchScore
    # True when every word of the query matches this client's name or email: the query asks
    # for this person and for nothing else.
    is_name_query: bool
