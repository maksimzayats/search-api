from abc import ABC


class Gateway(ABC):  # noqa: B024
    """Role: port to an external capability, or its adapter.

    Example:
        class StubSearchGateway(SearchGateway): ...
    """

    __slots__ = ()
