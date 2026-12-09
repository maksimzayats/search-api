from dataclasses import dataclass
from typing import Annotated

from diwire import Injected
from fastapi import APIRouter, HTTPException, Path, status

from search_api.core.clients.exceptions.client_email_already_exists_error import (
    ClientEmailAlreadyExistsError,
)
from search_api.core.clients.exceptions.client_not_found_error import ClientNotFoundError
from search_api.core.clients.field_types import ClientId
from search_api.core.clients.use_cases.add_client_document import (
    AddClientDocumentCommand,
    AddClientDocumentUseCase,
)
from search_api.core.clients.use_cases.create_client import (
    CreateClientCommand,
    CreateClientUseCase,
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

    Example:
        controller.register(router)
    """

    _create_client_use_case: Injected[CreateClientUseCase]
    _add_client_document_use_case: Injected[AddClientDocumentUseCase]

    def register(self, registry: APIRouter) -> None:
        """Register the client routes."""
        registry.add_api_route(
            path="/clients",
            endpoint=self.create_client,
            methods=["POST"],
            status_code=status.HTTP_201_CREATED,
            summary="Create a client",
            responses={
                status.HTTP_409_CONFLICT: {
                    "description": "A client with this email already exists (case-insensitive)",
                },
            },
        )
        registry.add_api_route(
            path="/clients/{id}/documents",
            endpoint=self.add_client_document,
            methods=["POST"],
            status_code=status.HTTP_201_CREATED,
            summary="Add a document to a client",
            responses={status.HTTP_404_NOT_FOUND: {"description": "Client not found"}},
        )

    async def create_client(self, request: CreateClientRequestSchema) -> ClientResponseSchema:
        """Create a client."""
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
        return ClientResponseSchema.from_dto(result.client)

    async def add_client_document(
        self,
        client_id: Annotated[ClientId, Path(alias="id", description="ID of the client.")],
        request: CreateDocumentRequestSchema,
    ) -> DocumentResponseSchema:
        """Add a document to an existing client."""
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
        return DocumentResponseSchema.from_result(result)
