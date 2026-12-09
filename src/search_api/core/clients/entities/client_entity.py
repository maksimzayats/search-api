from dataclasses import dataclass

from search_api.foundation.entity import Entity


@dataclass(frozen=True, kw_only=True, slots=True)
class ClientEntity(Entity):
    """An advisor's client.

    Example:
        ClientEntity(id="c1", first_name="John", last_name="Doe", email="john@x.com")
    """

    id: str
    first_name: str
    last_name: str
    email: str
    description: str | None = None
    social_links: tuple[str, ...] = ()
