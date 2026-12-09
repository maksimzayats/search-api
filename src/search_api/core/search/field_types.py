"""Typed fields of the search scope. See `core/clients/field_types.py` for the approach."""

from typing import Annotated
from uuid import UUID

from pydantic import Field, StringConstraints

from search_api.core.search.enums.search_result_type_enum import SearchResultTypeEnum

type SearchText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    Field(description="Free-text search query.", examples=["NevisWealth", "address proof"]),
]
type SearchResultType = Annotated[
    SearchResultTypeEnum,
    Field(description="Kind of object that matched.", examples=["client"]),
]
type SearchResultId = Annotated[
    UUID,
    Field(
        description="ID of the matched client or document.",
        examples=["8d0c1a52-4b6e-4f2a-9d43-1c2f3e4a5b6c"],
    ),
]
type SearchScore = Annotated[
    float,
    Field(ge=0, le=1, description="Relevance from 0 (weak) to 1 (exact).", examples=[0.87]),
]
