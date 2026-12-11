"""Use case for fetching a single document belonging to a specific client."""

from dataclasses import dataclass

from diwire import Injected

from search_api.core.clients.dtos.document_dto import DocumentDTO
from search_api.core.clients.exceptions.document_not_found_error import DocumentNotFoundError
from search_api.core.clients.field_types import ClientId, DocumentId
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.query import Query
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


@dataclass(frozen=True, kw_only=True, slots=True)
class GetClientDocumentQuery(Query):
    """Input for reading one document of a client.

    Example:
        `GetClientDocumentQuery(client_id=john_id, document_id=utility_bill_id)`.
    """

    client_id: ClientId
    document_id: DocumentId


class GetClientDocumentResult(Result):
    """Output of reading one document of a client.

    Example:
        `GetClientDocumentResult(document=DocumentDTO(id=..., title="Utility bill", ...))`.
    """

    document: DocumentDTO


@dataclass(kw_only=True, slots=True)
class GetClientDocumentUseCase(UseCase):
    """Return one stored document of a client, with its summary.

    Verifies ownership (`document.client_id == query.client_id`) so a document ID cannot be
    read under another client's path.

    Example:
        `(john_id, john_bill_id)` -> `GetClientDocumentResult(document=...)`.
        `(jane_id, john_bill_id)` -> raises `DocumentNotFoundError`.
    """

    _document_repository: Injected[DocumentRepository]
    _transaction_factory: Injected[TransactionFactory]

    async def execute(self, *, query: GetClientDocumentQuery) -> GetClientDocumentResult:
        """Return the document with the given ID if it belongs to the given client.

        Example:
            Matching owner + ID -> `GetClientDocumentResult(document=DocumentDTO(...))`.
            Missing document or wrong client -> raises `DocumentNotFoundError`.

        Raises:
            DocumentNotFoundError: If the document does not exist, or belongs to another
                client (also if the client does not exist).

        """
        async with self._transaction_factory.begin() as transaction:
            document = await self._document_repository.get(
                document_id=query.document_id,
                transaction=transaction,
            )
        # Treat wrong-owner the same as missing so callers cannot probe foreign document IDs.
        if document is None or document.client_id != query.client_id:
            raise DocumentNotFoundError(client_id=query.client_id, document_id=query.document_id)

        return GetClientDocumentResult(document=DocumentDTO.from_entity(entity=document))
