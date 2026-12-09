from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class Entity:
    """Role: framework-free core state.

    Example:
        class ClientEntity(Entity): ...
    """
