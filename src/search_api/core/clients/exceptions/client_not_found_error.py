"""Domain error raised when a requested client ID does not exist."""

from search_api.core.clients.field_types import ClientId
from search_api.foundation.error import Error


class ClientNotFoundError(Error):
    """Raised when a client with the given ID does not exist.

    Mapped to HTTP 404 Not Found in `ClientsController`.

    Example:
        `GET /clients/00000000-...` for an unknown ID -> raises
        `ClientNotFoundError(client_id=UUID("00000000-..."))`.
    """

    def __init__(self, *, client_id: ClientId) -> None:
        """Store the missing client ID."""
        super().__init__(f"Client {client_id} not found.")
        self.client_id = client_id
