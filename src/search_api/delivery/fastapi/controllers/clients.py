"""FastAPI controller for client and client-document CRUD endpoints."""

from dataclasses import dataclass
from typing import Annotated, Any

from diwire import Injected
from fastapi import APIRouter, HTTPException, Path, Response, status

from search_api.core.clients.exceptions.client_email_already_exists_error import (
    ClientEmailAlreadyExistsError,
)
from search_api.core.clients.exceptions.client_not_found_error import ClientNotFoundError
from search_api.core.clients.exceptions.document_not_found_error import DocumentNotFoundError
from search_api.core.clients.field_types import ClientId, DocumentId
from search_api.core.clients.use_cases.add_client_document import (
    AddClientDocumentCommand,
    AddClientDocumentUseCase,
)
from search_api.core.clients.use_cases.create_client import (
    CreateClientCommand,
    CreateClientUseCase,
)
from search_api.core.clients.use_cases.get_client import GetClientQuery, GetClientUseCase
from search_api.core.clients.use_cases.get_client_document import (
    GetClientDocumentQuery,
    GetClientDocumentUseCase,
)
from search_api.delivery.fastapi.schemas.clients_schema import (
    ClientResponseSchema,
    CreateClientRequestSchema,
    CreateDocumentRequestSchema,
    DocumentResponseSchema,
)
from search_api.foundation.controller import Controller


@dataclass(kw_only=True, slots=True)
class ClientsController(Controller[APIRouter]):
    """HTTP routes for clients and their documents."""

    _create_client_use_case: Injected[CreateClientUseCase]
    _get_client_use_case: Injected[GetClientUseCase]
    _add_client_document_use_case: Injected[AddClientDocumentUseCase]
    _get_client_document_use_case: Injected[GetClientDocumentUseCase]

    def register(self, *, registry: APIRouter) -> None:
        """Register the four full-path client and document routes on `registry`."""
        registry.add_api_route(
            path="/clients",
            endpoint=self.create_client,
            methods=["POST"],
            status_code=status.HTTP_201_CREATED,
            summary="Create a client",
            responses=self._create_client_responses(),
        )
        registry.add_api_route(
            path="/clients/{id}",
            endpoint=self.get_client,
            methods=["GET"],
            status_code=status.HTTP_200_OK,
            summary="Get a client",
            responses={status.HTTP_404_NOT_FOUND: {"description": "Client not found"}},
        )
        registry.add_api_route(
            path="/clients/{id}/documents",
            endpoint=self.add_client_document,
            methods=["POST"],
            status_code=status.HTTP_201_CREATED,
            summary="Add a document to a client",
            description=(
                "Stores the document and makes it searchable. If `ANTHROPIC_API_KEY` is set, "
                "Claude writes a short `summary` of the document first."
            ),
            responses=self._add_client_document_responses(),
        )
        registry.add_api_route(
            path="/clients/{id}/documents/{document_id}",
            endpoint=self.get_client_document,
            methods=["GET"],
            status_code=status.HTTP_200_OK,
            summary="Get a document of a client",
            responses={
                status.HTTP_404_NOT_FOUND: {
                    "description": "Client not found, or the client has no such document",
                },
            },
        )

    async def create_client(
        self,
        *,
        request: CreateClientRequestSchema,
        response: Response,
    ) -> ClientResponseSchema:
        """Create a client and return it with a `Location` header."""
        command = CreateClientCommand(
            first_name=request.first_name,
            last_name=request.last_name,
            email=request.email,
            description=request.description,
            social_links=request.social_links,
        )
        try:
            result = await self._create_client_use_case.execute(command=command)
        except ClientEmailAlreadyExistsError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A client with this email already exists.",
            ) from error
        response.headers["Location"] = f"/clients/{result.client.id}"
        return ClientResponseSchema.from_dto(dto=result.client)

    async def get_client(
        self,
        *,
        client_id: Annotated[ClientId, Path(alias="id", description="ID of the client.")],
    ) -> ClientResponseSchema:
        """Return a stored client by ID, or HTTP 404 if not found."""
        query = GetClientQuery(client_id=client_id)
        try:
            result = await self._get_client_use_case.execute(query=query)
        except ClientNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Client not found.",
            ) from error
        return ClientResponseSchema.from_dto(dto=result.client)

    async def add_client_document(
        self,
        *,
        client_id: Annotated[ClientId, Path(alias="id", description="ID of the client.")],
        request: CreateDocumentRequestSchema,
        response: Response,
    ) -> DocumentResponseSchema:
        """Add a document to an existing client, summarize and embed it, and set `Location`."""
        command = AddClientDocumentCommand(
            client_id=client_id,
            title=request.title,
            content=request.content,
        )
        try:
            result = await self._add_client_document_use_case.execute(command=command)
        except ClientNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Client not found.",
            ) from error
        response.headers["Location"] = (
            f"/clients/{result.document.client_id}/documents/{result.document.id}"
        )
        return DocumentResponseSchema.from_dto(dto=result.document)

    async def get_client_document(
        self,
        *,
        client_id: Annotated[ClientId, Path(alias="id", description="ID of the client.")],
        document_id: Annotated[DocumentId, Path(description="ID of the document.")],
    ) -> DocumentResponseSchema:
        """Return one document belonging to the client, or HTTP 404."""
        query = GetClientDocumentQuery(client_id=client_id, document_id=document_id)
        try:
            result = await self._get_client_document_use_case.execute(query=query)
        except DocumentNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            ) from error
        return DocumentResponseSchema.from_dto(dto=result.document)

    def _create_client_responses(self) -> dict[int | str, dict[str, Any]]:
        return {
            status.HTTP_201_CREATED: self._created_response_spec(
                description="The client is created.",
                location_example="/clients/8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c",
            ),
            status.HTTP_409_CONFLICT: {
                "description": "A client with this email already exists (case-insensitive)",
            },
        }

    def _add_client_document_responses(self) -> dict[int | str, dict[str, Any]]:
        return {
            status.HTTP_201_CREATED: self._created_response_spec(
                description="The document is stored, with its summary.",
                location_example=(
                    "/clients/8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c"
                    "/documents/5b7e9c1d-2f3a-4b5c-8d6e-7f8091a2b3c4"
                ),
            ),
            status.HTTP_404_NOT_FOUND: {"description": "Client not found"},
        }

    def _created_response_spec(
        self,
        *,
        description: str,
        location_example: str,
    ) -> dict[str, Any]:
        """Build the OpenAPI `201` response entry documenting the `Location` header."""
        return {
            "description": description,
            "headers": {
                "Location": {
                    "description": "Path of the new resource. GET it to read the resource again.",
                    "schema": {"type": "string", "examples": [location_example]},
                },
            },
        }
