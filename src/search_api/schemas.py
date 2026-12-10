"""The request and response bodies of the API. `Client` and `Document` are the TASK.md models."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ClientCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: str = Field(min_length=1, max_length=100, examples=["John"])
    last_name: str = Field(min_length=1, max_length=100, examples=["Doe"])
    email: EmailStr = Field(
        description="Unique among clients, without letter case.",
        examples=["john.doe@neviswealth.com"],
    )
    description: str | None = Field(
        default=None,
        max_length=2000,
        description="Free-text notes about the client.",
        examples=["Retired engineer. Prefers low-risk ETFs."],
    )
    social_links: list[str] = Field(
        default=[],
        description="URLs of the client's social profiles.",
        examples=[["https://www.linkedin.com/in/johndoe"]],
    )


class Client(ClientCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


class DocumentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200, examples=["Utility bill, March 2026"])
    content: str = Field(
        min_length=1,
        max_length=100_000,
        description="Full text of the document.",
        examples=["Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."],
    )


class Document(DocumentCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_id: UUID
    summary: str | None = Field(
        description=(
            "One or two sentences: what the document is and what an advisor can use it for. "
            "Claude writes it when the document is added. Null if no API key is set."
        ),
        examples=["Electricity bill for 12 Baker Street, London; usable as proof of address."],
    )
    created_at: datetime


class SearchHitDocument(BaseModel):
    """A matched document without its full text."""

    id: UUID
    title: str
    summary: str | None
    snippet: str = Field(description="Start of the part of the document that matched best.")
    created_at: datetime


class SearchHit(BaseModel):
    """One search result: a client, or a document with the client who owns it."""

    type: Literal["client", "document"]
    score: float = Field(
        description=(
            "Relevance from 0 to 1. Hits are sorted by it, best first. Clients and documents "
            "are scored in different ways, so compare scores within one type."
        ),
        examples=[0.87],
    )
    client: Client = Field(description="The matched client, or the owner of the document.")
    document: SearchHitDocument | None = Field(description="Null for a client hit.")
