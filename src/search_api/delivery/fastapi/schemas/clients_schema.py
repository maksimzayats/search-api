from typing import Self

from pydantic import ConfigDict, Field
from pydantic.json_schema import SkipJsonSchema

from search_api.core.clients.dtos.client_dto import ClientDTO
from search_api.core.clients.field_types import (
    ClientDescription,
    ClientId,
    CreatedAt,
    DocumentContent,
    DocumentId,
    DocumentTitle,
    Email,
    FirstName,
    LastName,
    SocialLinks,
)
from search_api.core.clients.use_cases.add_client_document import AddClientDocumentResult
from search_api.foundation.schema import Schema


class CreateClientRequestSchema(Schema):
    """Body of `POST /clients`.

    Example:
        CreateClientRequestSchema(first_name="John", last_name="Doe", email="john@x.com")
    """

    first_name: FirstName
    last_name: LastName
    email: Email
    description: ClientDescription | SkipJsonSchema[None] = None
    social_links: SocialLinks = ()


class ClientResponseSchema(Schema):
    """A client in HTTP responses.

    Example:
        ClientResponseSchema.from_dto(client_dto)
    """

    model_config = ConfigDict(title="Client")

    id: ClientId
    first_name: FirstName
    last_name: LastName
    email: Email
    description: ClientDescription | SkipJsonSchema[None] = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    social_links: SocialLinks

    @classmethod
    def from_dto(cls, dto: ClientDTO) -> Self:
        """Build the response from a client DTO."""
        return cls(
            id=dto.id,
            first_name=dto.first_name,
            last_name=dto.last_name,
            email=dto.email,
            description=dto.description,
            social_links=dto.social_links,
        )


class CreateDocumentRequestSchema(Schema):
    """Body of `POST /clients/{id}/documents`.

    Example:
        CreateDocumentRequestSchema(title="Utility bill", content="...")
    """

    title: DocumentTitle
    content: DocumentContent


class DocumentResponseSchema(Schema):
    """A document in HTTP responses.

    Example:
        DocumentResponseSchema.from_result(add_client_document_result)
    """

    model_config = ConfigDict(title="Document")

    id: DocumentId
    client_id: ClientId
    title: DocumentTitle
    content: DocumentContent
    created_at: CreatedAt

    @classmethod
    def from_result(cls, result: AddClientDocumentResult) -> Self:
        """Build the response from the add-document result."""
        return cls(
            id=result.id,
            client_id=result.client_id,
            title=result.title,
            content=result.content,
            created_at=result.created_at,
        )
