from abc import ABC, abstractmethod
from types import TracebackType


class Resource[ValueT](ABC):
    """Role: opens a long-lived object on first use and closes it when the container closes.

    Register it with `container.add_context_manager(TheResource, provides=TheValue)`. The
    container injects its `Injected` fields, awaits `__aenter__` on the first request for the
    value, and awaits `__aexit__` in `container.aclose()`. A class that needs the value
    injects `AsyncProvider[TheValue]` and awaits it.
    """

    __slots__ = ()

    @abstractmethod
    async def __aenter__(self) -> ValueT:
        """Open the object and return it."""

    @abstractmethod
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the object."""
