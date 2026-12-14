"""Typed fields of the clients scope.

Entities, DTOs, commands, and HTTP schemas use these aliases, so every layer shares one type
per field. Pydantic reads the metadata for validation and OpenAPI; stdlib dataclasses ignore it.

Example:
    `FirstName` strips whitespace and enforces 1..100 chars (`"  John  "` -> `"John"`).
    `DocumentContent` keeps original whitespace so chunk borders stay exact, while rejecting
    blank-only strings and NUL characters.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import EmailStr, Field, StringConstraints

from search_api.core.clients.enums.client_matched_field_enum import ClientMatchedFieldEnum
from search_api.core.shared.field_types import NO_NUL_PATTERN

type ClientId = Annotated[
    UUID,
    Field(
        description="Unique ID of the client.",
        examples=["8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c"],
    ),
]
type FirstName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=NO_NUL_PATTERN),
    Field(description="First name of the client.", examples=["John"]),
]
type LastName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=NO_NUL_PATTERN),
    Field(description="Last name of the client.", examples=["Doe"]),
]
type Email = Annotated[
    EmailStr,
    Field(description="Email address of the client.", examples=["john.doe@neviswealth.com"]),
]
type ClientDescription = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=2000, pattern=NO_NUL_PATTERN),
    Field(
        description="Free-text notes about the client.",
        examples=["Retired engineer. Prefers low-risk ETFs."],
    ),
]
type SocialLink = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=2048, pattern=r"^https?://[^\s\x00]+$"),
    Field(
        description="URL of a social profile. Must start with http:// or https://.",
        examples=["https://www.linkedin.com/in/johndoe"],
        json_schema_extra={"format": "uri"},
    ),
]
type SocialLinks = Annotated[
    tuple[SocialLink, ...],
    Field(
        description="Social profile URLs of the client. At most 20.",
        max_length=20,
        examples=[["https://www.linkedin.com/in/johndoe"]],
    ),
]
type DocumentId = Annotated[
    UUID,
    Field(
        description="Unique ID of the document.",
        examples=["5b7e9c1d-2f3a-4b5c-8d6e-7f8091a2b3c4"],
    ),
]
type DocumentTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200, pattern=NO_NUL_PATTERN),
    Field(description="Title of the document.", examples=["Utility bill, March 2026"]),
]
type DocumentContent = Annotated[
    str,
    # Require a non-space character and reject NUL throughout. Keep the original whitespace
    # so chunk borders match the submitted text.
    StringConstraints(min_length=1, max_length=100_000, pattern=r"^\s*[^\s\x00][^\x00]*$"),
    Field(
        description="Full text of the document. Must contain a non-space character.",
        examples=["Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."],
    ),
]
type DocumentSummary = Annotated[
    str | None,
    Field(
        description=(
            "One or two sentences that say what the document is and what an advisor can use it "
            "for. Written by an LLM when the document is added. Null if no summary is available "
            "(no API key, or the LLM call failed)."
        ),
        examples=["Electricity bill for 12 Baker Street, London; usable as proof of address."],
    ),
]
type DocumentChunkId = Annotated[
    UUID,
    Field(
        description="Unique ID of a document chunk.",
        examples=["0f1e2d3c-4b5a-4968-8776-a5b4c3d2e1f0"],
    ),
]
type ChunkIndex = Annotated[
    int,
    Field(ge=0, description="Position of the chunk in its document, from 0.", examples=[0]),
]
type ChunkContent = Annotated[
    str,
    Field(
        description="Text of one chunk: about 1200 characters of the document.",
        examples=["Electricity bill for 12 Baker Street, London."],
    ),
]
type DocumentPassage = Annotated[
    str,
    Field(
        description=(
            "Title, summary (if any), and one chunk of a document, separated by blank lines: "
            "the text that the embedding model and the reranker read for that chunk."
        ),
        examples=["Utility bill, March 2026\n\nUsable as proof of address.\n\nElectricity bill."],
    ),
]
type CreatedAt = Annotated[
    datetime,
    Field(
        description="Time when the document was created, in UTC.",
        examples=["2026-03-14T09:30:00Z"],
    ),
]
type ClientMatchScore = Annotated[
    float,
    Field(
        ge=0,
        le=1,
        description=(
            "Trigram word similarity of the best client field, from 0 to 1. For a two-word "
            "name with an exact surname, one adjacent swap in a first name of at least "
            "four characters scores at least 0.8."
        ),
        examples=[1.0],
    ),
]
type ClientMatchedField = Annotated[
    ClientMatchedFieldEnum,
    Field(description="Client field that matched the query best.", examples=["email"]),
]
type ChunkMatchScore = Annotated[
    float,
    Field(
        description=(
            "Raw score of one retriever for a chunk: full-text rank (BM25) or cosine "
            "similarity. Only the order within one retriever's list is meaningful."
        ),
        examples=[0.42],
    ),
]
