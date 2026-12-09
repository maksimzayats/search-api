from abc import ABC, abstractmethod


class Controller[RegistryT](ABC):
    """Role: HTTP layer. Registers routes and calls use cases.

    Example:
        class SearchController(Controller[APIRouter]): ...
    """

    __slots__ = ()

    @abstractmethod
    def register(self, registry: RegistryT) -> None:
        """Register this controller's routes on the given registry."""
        raise NotImplementedError
