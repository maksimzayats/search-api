from abc import ABC


class Repository(ABC):  # noqa: B024
    """Role: storage port (abstract) or storage adapter (concrete).

    Example:
        class InMemoryClientRepository(ClientRepository): ...
    """

    __slots__ = ()
