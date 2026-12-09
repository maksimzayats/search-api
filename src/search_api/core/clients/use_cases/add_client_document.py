from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from diwire import Injected

from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.exceptions.client_not_found_error import ClientNotFoundError
from search_api.core.clients.field_types import (
    ClientId,
    CreatedAt,
    DocumentContent,
    DocumentId,
    DocumentTitle,
)
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.foundation.command import Command
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


@dataclass(frozen=True, kw_only=True, slots=True)
class AddClientDocumentCommand(Command):
    """Input for adding a document to a client.

    Example:
        AddClientDocumentCommand(client_id=client_id, title="Bill", content="...")
    """

    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent


class AddClientDocumentResult(Result):
    """Output of adding a document: the stored document.

    Example:
        AddClientDocumentResult(id=document_id, client_id=client_id, title="Bill", ...)
    """

    id: DocumentId
    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent
    created_at: CreatedAt


@dataclass(kw_only=True, slots=True)
class AddClientDocumentUseCase(UseCase):
    """Store a new document for an existing client.

    Example:
        document = await use_case.execute(command=AddClientDocumentCommand(...))
    """

    _client_repository: Injected[ClientRepository]
    _document_repository: Injected[DocumentRepository]

    async def execute(self, *, command: AddClientDocumentCommand) -> AddClientDocumentResult:
        """Create the document and return it.

        Raises:
            ClientNotFoundError: If the client does not exist.

        """
        if await self._client_repository.get(client_id=command.client_id) is None:
            raise ClientNotFoundError(client_id=command.client_id)

        document = DocumentEntity(
            id=uuid4(),
            client_id=command.client_id,
            title=command.title,
            content=command.content,
            created_at=datetime.now(tz=UTC),
        )
        await self._document_repository.add(document=document)
        return AddClientDocumentResult(
            id=document.id,
            client_id=document.client_id,
            title=document.title,
            content=document.content,
            created_at=document.created_at,
        )
