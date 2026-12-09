from search_api.core.clients.field_types import ClientId
from search_api.foundation.error import Error


class ClientNotFoundError(Error):
    """Raised when a client with the given ID does not exist.

    Example:
        raise ClientNotFoundError(client_id=client_id)
    """

    def __init__(self, *, client_id: ClientId) -> None:
        """Store the missing client ID."""
        super().__init__(f"Client {client_id} not found.")
        self.client_id = client_id
