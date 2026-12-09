"""Typed fields of the clients scope.

Entities, DTOs, commands, and HTTP schemas use these aliases, so every layer shares one type
per field. Pydantic reads the metadata for validation and OpenAPI. Stdlib dataclasses ignore it.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import EmailStr, Field, StringConstraints

type ClientId = Annotated[
    UUID,
    Field(
        description="Unique ID of the client.",
        examples=["8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c"],
    ),
]
type FirstName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    Field(description="First name of the client.", examples=["John"]),
]
type LastName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    Field(description="Last name of the client.", examples=["Doe"]),
]
type Email = Annotated[
    EmailStr,
    Field(description="Email address of the client.", examples=["john.doe@neviswealth.com"]),
]
type ClientDescription = Annotated[
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None,
    Field(
        description="Free-text notes about the client.",
        examples=["Retired engineer. Prefers low-risk ETFs."],
    ),
]
type SocialLink = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=2048, pattern=r"^https?://\S+$"),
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
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    Field(description="Title of the document.", examples=["Utility bill, March 2026"]),
]
type DocumentContent = Annotated[
    str,
    StringConstraints(min_length=1, max_length=100_000),
    Field(
        description="Full text of the document.",
        examples=["Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."],
    ),
]
type CreatedAt = Annotated[
    datetime,
    Field(
        description="Time when the document was created, in UTC.",
        examples=["2026-03-14T09:30:00Z"],
    ),
]
