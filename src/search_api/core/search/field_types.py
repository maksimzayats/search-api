"""Typed fields of the search scope. See `core/clients/field_types.py` for the approach."""

from typing import Annotated

from pydantic import Field, StringConstraints

from search_api.core.clients.enums.client_matched_field_enum import ClientMatchedFieldEnum
from search_api.core.search.enums.search_hit_type_enum import SearchHitTypeEnum
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum

type SearchText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    Field(description="Free-text search query.", examples=["NevisWealth", "address proof"]),
]
type SearchLimit = Annotated[
    int,
    Field(
        ge=1,
        le=50,
        description=(
            "Maximum number of hits. Documents are also capped by the number of rerank "
            "candidates (10 by default)."
        ),
        examples=[10],
    ),
]
type SearchHitType = Annotated[
    SearchHitTypeEnum,
    Field(description="Kind of object that matched.", examples=["client"]),
]
type SearchScore = Annotated[
    float,
    Field(
        ge=0,
        le=1,
        description=(
            "Relevance from 0 (weak) to 1 (exact); hits are sorted by it. Clients: trigram "
            "word similarity of the best field. Documents: reranker probability (sigmoid of "
            "the cross-encoder logit), or the normalized RRF score if the reranker is off or "
            "timed out."
        ),
        examples=[0.87],
    ),
]
type MatchedBy = Annotated[
    tuple[SearchRetrieverEnum, ...],
    Field(
        description=(
            "Retrievers that found the hit: `trigram` for clients; `full_text` and/or "
            "`vector` for documents."
        ),
        examples=[["full_text", "vector"]],
    ),
]
type MatchedField = Annotated[
    ClientMatchedFieldEnum | None,
    Field(
        description="Client field that matched the query best. Null for document hits.",
        examples=["email"],
    ),
]
type Snippet = Annotated[
    str,
    Field(
        description="Start of the document chunk that matched best, at most about 300 characters.",
        examples=["Electricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."],
    ),
]
type RrfScore = Annotated[
    float,
    Field(
        ge=0,
        description=(
            "Reciprocal rank fusion score: the sum of 1 / (k + rank) over the retrievers that "
            "found the document."
        ),
        examples=[0.0325],
    ),
]
type RerankText = Annotated[
    str,
    Field(
        description="Passage for the reranker: document title, summary, and the best chunk.",
        examples=[
            (
                "Utility bill, March 2026\n\nElectricity bill; usable as proof of address.\n\n"
                "Electricity bill for 12 Baker Street, London."
            ),
        ],
    ),
]
type RerankScore = Annotated[
    float,
    Field(
        ge=0,
        le=1,
        description="Reranker relevance of a passage to the query: sigmoid of the logit.",
        examples=[0.25],
    ),
]
