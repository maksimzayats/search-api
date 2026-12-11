"""Role base class for HTTP route controllers."""

from abc import ABC, abstractmethod


class Controller[RegistryT](ABC):
    """Role: HTTP layer. Registers routes and delegates work to use cases.

    Controllers never call repositories, gateways, or services directly.

    Example:
        `ClientsController` registers `POST /clients` on an `APIRouter`, converts the request
        body to `CreateClientCommand`, and turns `ClientEmailAlreadyExistsError` into HTTP 409.
    """

    __slots__ = ()

    @abstractmethod
    def register(self, *, registry: RegistryT) -> None:
        """Register this controller's routes on the given registry.

        Example:
            `controller.register(registry=APIRouter(tags=["clients"]))` -> attaches
            `/clients` and `/clients/{id}/documents` routes to the router.
        """
