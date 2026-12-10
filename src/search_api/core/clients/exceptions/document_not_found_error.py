from search_api.core.clients.field_types import ClientId, DocumentId
from search_api.foundation.error import Error


class DocumentNotFoundError(Error):
    """Raised when the client has no document with the given ID."""

    def __init__(self, *, client_id: ClientId, document_id: DocumentId) -> None:
        """Store the client ID and the missing document ID."""
        super().__init__(f"Client {client_id} has no document {document_id}.")
        self.client_id = client_id
        self.document_id = document_id
