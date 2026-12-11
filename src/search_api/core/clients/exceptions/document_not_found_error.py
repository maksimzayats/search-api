"""Domain error raised when a client has no document with the requested ID."""

from search_api.core.clients.field_types import ClientId, DocumentId
from search_api.foundation.error import Error


class DocumentNotFoundError(Error):
    """Raised when the client has no document with the given ID.

    Also raised when the document belongs to a different client (avoids leaking existence
    across clients). Mapped to HTTP 404 Not Found in `ClientsController`.

    Example:
        Requesting Jane's document under John's `client_id` -> raises
        `DocumentNotFoundError(client_id=john_id, document_id=jane_doc_id)`.
    """

    def __init__(self, *, client_id: ClientId, document_id: DocumentId) -> None:
        """Store the client ID and the missing document ID."""
        super().__init__(f"Client {client_id} has no document {document_id}.")
        self.client_id = client_id
        self.document_id = document_id
