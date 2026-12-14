"""Domain error raised on case-insensitive duplicate client email."""

from search_api.core.clients.field_types import Email
from search_api.foundation.error import Error


class ClientEmailAlreadyExistsError(Error):
    """Raised when another client already has this email (case-insensitive).

    Mapped to HTTP 409 Conflict in `ClientsController.create_client`.
    """

    def __init__(self, *, email: Email) -> None:
        """Store the duplicate email."""
        super().__init__("A client with this email already exists.")
        self.email = email
