"""Role base class for framework-free domain entities."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class Entity:
    """Role: framework-free core state stored and loaded through repositories.

    Entities stay decoupled from SQLAlchemy (`Model`) and FastAPI (`Schema`).

    Example:
        `ClientEntity(id=..., first_name="John", last_name="Doe",
        email="john.doe@neviswealth.com")` -> persisted by `PostgresClientRepository.add`.
    """
