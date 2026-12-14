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
    DocumentSummary,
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
    """Input for adding a document to a client."""

    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent


class AddClientDocumentResult(Result):
    """Output of adding a document: the stored document (including generated summary)."""

    document: DocumentDTO


@dataclass(kw_only=True, slots=True)
class AddClientDocumentUseCase(UseCase):
    """Prepare searchable chunks between two short transactions."""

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

        Raises:
            ClientNotFoundError: If the client does not exist (also if it is deleted while
                the summary and the embeddings are computed).
        """
        await self._require_client(client_id=command.client_id)

        chunk_contents = self._chunking_service.split(text=command.content)
        summary = await self._summary_gateway.summarize(
            title=command.title, content=command.content
        )
        embeddings = await self._embed_chunks(
            title=command.title, summary=summary, chunk_contents=chunk_contents
        )

        document = self._new_document(command=command, summary=summary)
        chunks = self._build_chunks(
            document=document, chunk_contents=chunk_contents, embeddings=embeddings
        )
        await self._store(document=document, chunks=chunks)
        return AddClientDocumentResult(document=DocumentDTO.from_entity(entity=document))

    async def _require_client(self, *, client_id: ClientId) -> None:
        # Reject unknown clients before paying for a summary.
        async with self._transaction_factory.begin() as transaction:
            client = await self._client_repository.get(client_id=client_id, transaction=transaction)
        if client is None:
            raise ClientNotFoundError(client_id=client_id)

    async def _embed_chunks(
        self, *, title: DocumentTitle, summary: DocumentSummary, chunk_contents: list[ChunkContent]
    ) -> list[Embedding]:
        passages = [
            self._document_passage_service.build(title=title, summary=summary, chunk=chunk)
            for chunk in chunk_contents
        ]
        return await self._embedding_gateway.embed_passages(texts=passages)

    def _new_document(
        self, *, command: AddClientDocumentCommand, summary: DocumentSummary
    ) -> DocumentEntity:
        return DocumentEntity(
            id=uuid4(),
            client_id=command.client_id,
            title=command.title,
            content=command.content,
            summary=summary,
            created_at=datetime.now(tz=UTC),
        )

    def _build_chunks(
        self,
        *,
        document: DocumentEntity,
        chunk_contents: list[ChunkContent],
        embeddings: list[Embedding],
    ) -> list[DocumentChunkEntity]:
        """Pair each chunk string with its embedding and 0-based `chunk_index`."""
        embedding_model = self._embedding_gateway.model_name()
        chunks = []
        embedded_chunks = zip(chunk_contents, embeddings, strict=True)
        for chunk_index, (content, embedding) in enumerate(embedded_chunks):
            chunk = DocumentChunkEntity(
                id=uuid4(),
                document_id=document.id,
                client_id=document.client_id,
                chunk_index=chunk_index,
                content=content,
                embedding=embedding,
                embedding_model=embedding_model,
            )
            chunks.append(chunk)
        return chunks

    async def _store(self, *, document: DocumentEntity, chunks: list[DocumentChunkEntity]) -> None:
        # The document and its searchable chunks must become visible together.
        async with self._transaction_factory.begin() as transaction:
            await self._document_repository.add(document=document, transaction=transaction)
            await self._document_chunk_repository.add_many(chunks=chunks, transaction=transaction)
