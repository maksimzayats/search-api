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
    """HTTP routes for clients and their documents.

    Translates HTTP requests into use-case commands/queries, sets `Location` headers on 201
    responses, and maps domain errors to 404 or 409 responses.

    Example:
        `POST /clients` with John Doe -> 201 + `Location: /clients/<uuid>`.
        `POST /clients/<uuid>/documents` with utility bill -> 201 + `summary` field.
    """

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
            responses={
                status.HTTP_201_CREATED: self._created_response_spec(
                    description="The client is created.",
                    location_example="/clients/8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c",
                ),
                status.HTTP_409_CONFLICT: {
                    "description": "A client with this email already exists (case-insensitive)",
                },
            },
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
            responses={
                status.HTTP_201_CREATED: self._created_response_spec(
                    description="The document is stored, with its summary.",
                    location_example=(
                        "/clients/8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c"
                        "/documents/5b7e9c1d-2f3a-4b5c-8d6e-7f8091a2b3c4"
                    ),
                ),
                status.HTTP_404_NOT_FOUND: {"description": "Client not found"},
            },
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
        """Create a client and return it with a `Location` header.

        Example:
            `POST /clients` `{"first_name": "John", "last_name": "Doe",
            "email": "john.doe@neviswealth.com"}` -> HTTP 201 with `Location: /clients/<id>`
            (or HTTP 409 if the email already exists in any case).
        """
        try:
            result = await self._create_client_use_case.execute(
                command=CreateClientCommand(
                    first_name=request.first_name,
                    last_name=request.last_name,
                    email=request.email,
                    description=request.description,
                    social_links=request.social_links,
                ),
            )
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
        """Return a stored client by ID, or HTTP 404 if not found.

        Example:
            `GET /clients/8d0c1a52-...` -> HTTP 200 with John Doe's JSON body (or HTTP 404).
        """
        try:
            result = await self._get_client_use_case.execute(
                query=GetClientQuery(client_id=client_id),
            )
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
        """Add a document to an existing client, summarize and embed it, and set `Location`.

        Example:
            `POST /clients/<id>/documents` `{"title": "Utility bill", "content": "..."}` ->
            HTTP 201 with `Location: /clients/<id>/documents/<doc_id>` and generated `summary`
            (or HTTP 404 if the client does not exist).
        """
        try:
            result = await self._add_client_document_use_case.execute(
                command=AddClientDocumentCommand(
                    client_id=client_id,
                    title=request.title,
                    content=request.content,
                ),
            )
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
        """Return one document belonging to the client, or HTTP 404.

        Example:
            `GET /clients/<id>/documents/<doc_id>` -> HTTP 200 with title, content, and
            summary (or HTTP 404 if missing or owned by another client).
        """
        try:
            result = await self._get_client_document_use_case.execute(
                query=GetClientDocumentQuery(client_id=client_id, document_id=document_id),
            )
        except DocumentNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found.",
            ) from error
        return DocumentResponseSchema.from_dto(dto=result.document)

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
