"""Typed fields shared by both `clients` and `search` scopes.

Putting shared aliases here keeps the import order one-way (`shared` -> `clients` -> `search`).
See `core/clients/field_types.py` for how Pydantic reads these aliases for validation and OpenAPI.

Example:
    `SearchText` strips whitespace and rejects blanks: `"  address proof  "` -> `"address proof"`,
    `"   "` -> HTTP 422 validation error.
"""

from typing import Annotated

from pydantic import Field, StringConstraints

# Postgres text cannot contain U+0000. Other characters, including newlines, are valid.
NO_NUL_PATTERN = r"^[^\x00]*$"

type SearchText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500, pattern=NO_NUL_PATTERN),
    Field(description="Free-text search query.", examples=["NevisWealth", "address proof"]),
]
type Embedding = Annotated[
    tuple[float, ...],
    Field(
        description="Embedding vector of a text: 384 floats, normalized to length 1.",
        examples=[(0.012, -0.034, 0.051)],
    ),
]
type EmbeddingModelName = Annotated[
    str,
    Field(
        description="Name of the model that computed an embedding.",
        examples=["intfloat/multilingual-e5-small"],
    ),
]
type EmbeddingText = Annotated[
    str,
    Field(
        description="Text to embed: a document passage or a search query.",
        examples=["Utility bill, March 2026. Electricity bill for 12 Baker Street, London."],
    ),
]
