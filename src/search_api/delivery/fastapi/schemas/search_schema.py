"""Pydantic HTTP response schemas for `GET /search` hits."""

from typing import Annotated, Self

from pydantic import Field

from search_api.core.clients.field_types import (
    ClientId,
    CreatedAt,
    DocumentId,
    DocumentSummary,
    DocumentTitle,
    Email,
    FirstName,
    LastName,
)
from search_api.core.search.dtos.search_hit_client_dto import SearchHitClientDTO
from search_api.core.search.dtos.search_hit_document_dto import SearchHitDocumentDTO
from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.field_types import (
    MatchedBy,
    MatchedField,
    SearchHitType,
    SearchScore,
    Snippet,
)
from search_api.foundation.schema import Schema

CLIENT_EXAMPLE = {
    "id": "8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c",
    "first_name": "John",
    "last_name": "Doe",
    "email": "john.doe@neviswealth.com",
}
DOCUMENT_EXAMPLE = {
    "id": "5b7e9c1d-2f3a-4b5c-8d6e-7f8091a2b3c4",
    "title": "Utility bill, March 2026",
    "created_at": "2026-03-14T09:30:00Z",
    "summary": "Electricity bill for 12 Baker Street, London; usable as proof of address.",
    "snippet": "Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP.",
}
SEARCH_RESPONSE_EXAMPLE = [
    {
        "type": "client",
        "score": 1.0,
        "matched_by": ["trigram"],
        "matched_field": "email",
        "client": CLIENT_EXAMPLE,
        "document": None,
    },
    {
        "type": "document",
        "score": 0.365,
        "matched_by": ["full_text", "vector"],
        "matched_field": None,
        "client": CLIENT_EXAMPLE,
        "document": DOCUMENT_EXAMPLE,
    },
]


class SearchHitClientResponseSchema(Schema):
    """The client of a search hit: the matched client, or the owner of a matched document."""

    # Example:
    # {"id": "8d0c1a52-...", "first_name": "John", "last_name": "Doe",
    #  "email": "john.doe@neviswealth.com"}

    id: ClientId
    first_name: FirstName
    last_name: LastName
    email: Email

    @classmethod
    def from_dto(cls, *, dto: SearchHitClientDTO) -> Self:
        """Build the client sub-object from `SearchHitClientDTO`."""
        return cls(id=dto.id, first_name=dto.first_name, last_name=dto.last_name, email=dto.email)


class SearchHitDocumentResponseSchema(Schema):
    """The matched document, with a snippet of its best-matching part."""

    # Example:
    # {"id": "5b7e9c1d-...", "title": "Utility bill, March 2026", "created_at": "...",
    #  "summary": "Usable as proof of address.", "snippet": "Electricity bill..."}

    id: DocumentId
    title: DocumentTitle
    created_at: CreatedAt
    summary: DocumentSummary
    snippet: Snippet

    @classmethod
    def from_dto(cls, *, dto: SearchHitDocumentDTO) -> Self:
        """Build the document sub-object from `SearchHitDocumentDTO`."""
        return cls(
            id=dto.id,
            title=dto.title,
            created_at=dto.created_at,
            summary=dto.summary,
            snippet=dto.snippet,
        )


class SearchHitResponseSchema(Schema):
    """One item of the `GET /search` response: a client, or a document with its owner."""

    # Client hit:
    # {"type": "client", "score": 1.0, "matched_by": ["trigram"],
    #  "matched_field": "email", "client": {...}, "document": null}
    # Document hit:
    # {"type": "document", "score": 0.365, "matched_by": ["vector"],
    #  "matched_field": null, "client": {...}, "document": {...}}

    type: SearchHitType
    score: SearchScore
    matched_by: MatchedBy
    matched_field: MatchedField
    client: Annotated[
        SearchHitClientResponseSchema,
        Field(
            description="The matched client, or for a document hit the client who owns it.",
            examples=[CLIENT_EXAMPLE],
        ),
    ]
    document: Annotated[
        SearchHitDocumentResponseSchema | None,
        Field(
            description="The matched document. Null for client hits.", examples=[DOCUMENT_EXAMPLE]
        ),
    ]

    @classmethod
    def from_dto(cls, *, dto: SearchHitDTO) -> Self:
        """Build one HTTP search-hit item from a `SearchHitDTO`."""
        document = None
        if dto.document is not None:
            document = SearchHitDocumentResponseSchema.from_dto(dto=dto.document)
        return cls(
            type=dto.type,
            score=dto.score,
            matched_by=dto.matched_by,
            matched_field=dto.matched_field,
            client=SearchHitClientResponseSchema.from_dto(dto=dto.client),
            document=document,
        )
