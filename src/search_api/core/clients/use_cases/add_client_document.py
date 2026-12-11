"""Use case for ingesting a client document: chunk, summarize, embed, and store."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from diwire import Injected

from search_api.core.clients.dtos.document_dto import DocumentDTO
from search_api.core.clients.entities.document_chunk_entity import DocumentChunkEntity
from search_api.core.clients.entities.document_entity import DocumentEntity
from search_api.core.clients.exceptions.client_not_found_error import ClientNotFoundError
from search_api.core.clients.field_types import (
    ChunkContent,
    ClientId,
    DocumentContent,
    DocumentTitle,
)
from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.core.clients.repositories.client_repository import ClientRepository
from search_api.core.clients.repositories.document_chunk_repository import (
    DocumentChunkRepository,
)
from search_api.core.clients.repositories.document_repository import DocumentRepository
from search_api.core.clients.services.chunking_service import ChunkingService
from search_api.core.clients.services.document_passage_service import DocumentPassageService
from search_api.core.shared.field_types import Embedding
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.transactions.transaction_factory import TransactionFactory
from search_api.foundation.command import Command
from search_api.foundation.result import Result
from search_api.foundation.use_case import UseCase


@dataclass(frozen=True, kw_only=True, slots=True)
class AddClientDocumentCommand(Command):
    """Input for adding a document to a client.

    Example:
        `AddClientDocumentCommand(client_id=john_id, title="Scan 2026-11-03",
        content="Electricity bill from Iberdrola for Calle de Serrano 41, Madrid.")`.
    """

    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent


class AddClientDocumentResult(Result):
    """Output of adding a document: the stored document (including generated summary).

    Example:
        `AddClientDocumentResult(document=DocumentDTO(id=..., summary="Usable as proof of
        address.", ...))`.
    """

    document: DocumentDTO


@dataclass(kw_only=True, slots=True)
class AddClientDocumentUseCase(UseCase):
    """Store a new document for an existing client, with its summary and searchable chunks.

    Steps:
    1. Check the client exists (transaction 1) so we fail fast before paying for an LLM call.
    2. Split text into chunks, ask Claude for a summary, and embed each
       `title + summary + chunk` passage (all outside any DB transaction).
    3. Insert the document and all chunks together (transaction 2).

    Example:
        Input: John's `client_id` + Iberdrola utility bill ->
        Output: `AddClientDocumentResult` with `summary="October 2026 electricity bill;
        usable as proof of address."`, plus 1+ embedded chunks stored in `document_chunks`.
    """

    _client_repository: Injected[ClientRepository]
    _document_repository: Injected[DocumentRepository]
    _document_chunk_repository: Injected[DocumentChunkRepository]
    _transaction_factory: Injected[TransactionFactory]
    _chunking_service: Injected[ChunkingService]
    _document_passage_service: Injected[DocumentPassageService]
    _summary_gateway: Injected[SummaryGateway]
    _embedding_gateway: Injected[EmbeddingGateway]

    async def execute(self, *, command: AddClientDocumentCommand) -> AddClientDocumentResult:
        """Create the document and its chunks, and return the stored document.

        Example:
            `execute(command=AddClientDocumentCommand(client_id=john_id,
            title="Utility bill", content="Electricity bill for 12 Baker Street."))` ->
            `AddClientDocumentResult(document=DocumentDTO(...))`.

        Raises:
            ClientNotFoundError: If the client does not exist (also if it is deleted while
                the summary and the embeddings are computed).

        """
        # Transaction 1: verify client exists before calling external LLM / embedding models.
        async with self._transaction_factory.begin() as transaction:
            client = await self._client_repository.get(
                client_id=command.client_id,
                transaction=transaction,
            )
        if client is None:
            raise ClientNotFoundError(client_id=command.client_id)

        # Pure chunking + external gateways run with no DB connection held open.
        chunk_contents = self._chunking_service.split(text=command.content)
        summary = await self._summary_gateway.summarize(
            title=command.title,
            content=command.content,
        )
        embeddings = await self._embedding_gateway.embed_passages(
            texts=[
                self._document_passage_service.build(
                    title=command.title,
                    summary=summary,
                    chunk=chunk,
                )
                for chunk in chunk_contents
            ],
        )

        document = DocumentEntity(
            id=uuid4(),
            client_id=command.client_id,
            title=command.title,
            content=command.content,
            summary=summary,
            created_at=datetime.now(tz=UTC),
        )
        chunks = self._build_chunks(
            document=document,
            chunk_contents=chunk_contents,
            embeddings=embeddings,
        )
        # Transaction 2: persist document and chunks atomically (all or nothing).
        async with self._transaction_factory.begin() as transaction:
            await self._document_repository.add(document=document, transaction=transaction)
            await self._document_chunk_repository.add_many(
                chunks=chunks,
                transaction=transaction,
            )

        return AddClientDocumentResult(document=DocumentDTO.from_entity(entity=document))

    def _build_chunks(
        self,
        *,
        document: DocumentEntity,
        chunk_contents: list[ChunkContent],
        embeddings: list[Embedding],
    ) -> list[DocumentChunkEntity]:
        """Pair each chunk string with its embedding and 0-based `chunk_index`.

        Example:
            2 chunk texts + 2 vectors -> `[DocumentChunkEntity(chunk_index=0, ...),
            DocumentChunkEntity(chunk_index=1, ...)]` tagged with the active model name.
        """
        embedding_model = self._embedding_gateway.model_name()
        return [
            DocumentChunkEntity(
                id=uuid4(),
                document_id=document.id,
                client_id=document.client_id,
                chunk_index=chunk_index,
                content=chunk_content,
                embedding=embedding,
                embedding_model=embedding_model,
            )
            for chunk_index, (chunk_content, embedding) in enumerate(
                zip(chunk_contents, embeddings, strict=True),
            )
        ]
