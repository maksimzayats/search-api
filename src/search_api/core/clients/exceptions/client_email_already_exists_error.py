from search_api.core.clients.field_types import Email
from search_api.foundation.error import Error


class ClientEmailAlreadyExistsError(Error):
    """Raised when another client already has this email (case-insensitive).

    Example:
        raise ClientEmailAlreadyExistsError(email="john@x.com")
    """

    def __init__(self, *, email: Email) -> None:
        """Store the duplicate email."""
        super().__init__("A client with this email already exists.")
        self.email = email
