"""Pydantic HTTP request and response schemas for client and document endpoints."""

from typing import Self

from pydantic import ConfigDict, Field
from pydantic.json_schema import SkipJsonSchema

from search_api.core.clients.dtos.client_dto import ClientDTO
from search_api.core.clients.dtos.document_dto import DocumentDTO
from search_api.core.clients.field_types import (
    ClientDescription,
    ClientId,
    CreatedAt,
    DocumentContent,
    DocumentId,
    DocumentSummary,
    DocumentTitle,
    Email,
    FirstName,
    LastName,
    SocialLinks,
)
from search_api.foundation.schema import Schema


class CreateClientRequestSchema(Schema):
    """JSON request body of `POST /clients`."""

    # The docstring above is published in /openapi.json, so the example stays in a comment.
    # Example body: {"first_name": "John", "last_name": "Doe",
    #                "email": "john.doe@neviswealth.com"}

    first_name: FirstName
    last_name: LastName
    email: Email
    # SkipJsonSchema[None] keeps OpenAPI showing a string field (matching TASK.md) while optional.
    description: ClientDescription | SkipJsonSchema[None] = None
    social_links: SocialLinks = ()


class ClientResponseSchema(Schema):
    """A client in HTTP responses."""

    # Published as `Client` in OpenAPI (the name from TASK.md). Example:
    # {"id": "8d0c1a52-...", "first_name": "John", "last_name": "Doe",
    #  "email": "john.doe@neviswealth.com", "social_links": []}

    model_config = ConfigDict(title="Client")

    id: ClientId
    first_name: FirstName
    last_name: LastName
    email: Email
    # Omit `description` from JSON when unset instead of emitting `"description": null`.
    description: ClientDescription | SkipJsonSchema[None] = Field(
        default=None,
        exclude_if=lambda description: description is None,
    )
    social_links: SocialLinks

    @classmethod
    def from_dto(cls, *, dto: ClientDTO) -> Self:
        """Build the HTTP response schema from a `ClientDTO`."""
        return cls(
            id=dto.id,
            first_name=dto.first_name,
            last_name=dto.last_name,
            email=dto.email,
            description=dto.description,
            social_links=dto.social_links,
        )


class CreateDocumentRequestSchema(Schema):
    """JSON request body of `POST /clients/{id}/documents`."""

    # Example body: {"title": "Utility bill, March 2026", "content": "Electricity bill."}

    title: DocumentTitle
    content: DocumentContent


class DocumentResponseSchema(Schema):
    """A document in HTTP responses, with its summary."""

    # Published as `Document` in OpenAPI (the name from TASK.md). Example:
    # {"id": "5b7e9c1d-...", "client_id": "8d0c1a52-...", "title": "Utility bill",
    #  "content": "...", "summary": "Usable as proof of address.", "created_at": "..."}

    model_config = ConfigDict(title="Document")

    id: DocumentId
    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent
    summary: DocumentSummary
    created_at: CreatedAt

    @classmethod
    def from_dto(cls, *, dto: DocumentDTO) -> Self:
        """Build the HTTP response schema from a `DocumentDTO`."""
        return cls(
            id=dto.id,
            client_id=dto.client_id,
            title=dto.title,
            content=dto.content,
            summary=dto.summary,
            created_at=dto.created_at,
        )
