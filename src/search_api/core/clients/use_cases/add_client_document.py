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
from search_api.core.shared.field_types import Embedding, EmbeddingText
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
    """Output of adding a document: the stored document."""

    document: DocumentDTO


@dataclass(kw_only=True, slots=True)
class AddClientDocumentUseCase(UseCase):
    """Store a new document for an existing client, with its summary and searchable chunks.

    Steps: check the client (transaction 1), split the text into chunks, ask the LLM for a
    summary, embed every chunk, then store the document and its chunks (transaction 2). The
    LLM and the embedding model run between the transactions, so no database connection waits
    for them.
    """

    _client_repository: Injected[ClientRepository]
    _document_repository: Injected[DocumentRepository]
    _document_chunk_repository: Injected[DocumentChunkRepository]
    _transaction_factory: Injected[TransactionFactory]
    _chunking_service: Injected[ChunkingService]
    _summary_gateway: Injected[SummaryGateway]
    _embedding_gateway: Injected[EmbeddingGateway]

    async def execute(self, *, command: AddClientDocumentCommand) -> AddClientDocumentResult:
        """Create the document and its chunks, and return the document.

        Raises:
            ClientNotFoundError: If the client does not exist (also if it is deleted while
                the summary and the embeddings are computed).

        """
        async with self._transaction_factory.begin() as transaction:
            client = await self._client_repository.get(
                client_id=command.client_id,
                transaction=transaction,
            )
        if client is None:
            raise ClientNotFoundError(client_id=command.client_id)

        chunk_contents = self._chunking_service.split(text=command.content)
        summary = await self._summary_gateway.summarize(
            title=command.title,
            content=command.content,
        )
        embeddings = await self._embedding_gateway.embed_passages(
            texts=[
                self._embedding_text(title=command.title, summary=summary, chunk=chunk)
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
        """Return one chunk entity per chunk text and its embedding, in document order."""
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

    def _embedding_text(
        self,
        *,
        title: DocumentTitle,
        summary: DocumentSummary,
        chunk: ChunkContent,
    ) -> EmbeddingText:
        """Return the text to embed for one chunk: title, summary (if any), and chunk.

        The summary says what the document is for ("proof of address"), so a chunk matches
        queries that its own words do not contain.
        """
        parts = [title, summary, chunk] if summary is not None else [title, chunk]
        return "\n\n".join(parts)
