from datetime import datetime
from typing import Self

from pydantic import EmailStr, Field

from search_api.core.clients.dtos.client_dto import ClientDTO
from search_api.core.clients.dtos.document_dto import DocumentDTO
from search_api.foundation.schema import Schema


class CreateClientRequestSchema(Schema):
    """Body of `POST /clients`.

    Example:
        CreateClientRequestSchema(first_name="John", last_name="Doe", email="john@x.com")
    """

    first_name: str
    last_name: str
    email: EmailStr
    description: str | None = None
    social_links: list[str] = Field(default_factory=list)


class ClientResponseSchema(Schema):
    """A client in HTTP responses.

    Example:
        ClientResponseSchema.from_dto(client_dto)
    """

    id: str
    first_name: str
    last_name: str
    email: EmailStr
    description: str | None
    social_links: list[str]

    @classmethod
    def from_dto(cls, dto: ClientDTO) -> Self:
        """Build the response from a client DTO."""
        return cls(
            id=dto.id,
            first_name=dto.first_name,
            last_name=dto.last_name,
            email=dto.email,
            description=dto.description,
            social_links=list(dto.social_links),
        )


class CreateDocumentRequestSchema(Schema):
    """Body of `POST /clients/{id}/documents`.

    Example:
        CreateDocumentRequestSchema(title="Utility bill", content="...")
    """

    title: str
    content: str


class DocumentResponseSchema(Schema):
    """A document in HTTP responses.

    Example:
        DocumentResponseSchema.from_dto(document_dto)
    """

    id: str
    client_id: str
    title: str
    content: str
    created_at: datetime

    @classmethod
    def from_dto(cls, dto: DocumentDTO) -> Self:
        """Build the response from a document DTO."""
        return cls(
            id=dto.id,
            client_id=dto.client_id,
            title=dto.title,
            content=dto.content,
            created_at=dto.created_at,
        )
