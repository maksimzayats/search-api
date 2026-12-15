"""Typed fields of the search scope (limits, scores, snippets, reranker shapes).

See `core/clients/field_types.py` for how Pydantic uses these aliases for validation and
OpenAPI documentation.

Example:
    `SearchLimit` accepts integers 1..50 (`limit=10` -> valid, `limit=0` -> HTTP 422).
    `SearchScore` holds a 0..1 score: trigram similarity for clients (`1.0` for exact word
    match), or cross-encoder sigmoid score for documents (`0.25` for a utility bill on
    `"address proof"`).
"""

from typing import Annotated

from pydantic import Field

from search_api.core.clients.enums.client_matched_field_enum import ClientMatchedFieldEnum
from search_api.core.search.enums.search_hit_type_enum import SearchHitTypeEnum
from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum

type SearchLimit = Annotated[
    int,
    Field(
        ge=1,
        le=50,
        description=(
            "Maximum number of hits. Documents are also capped by the number of rerank "
            "candidates (15 by default)."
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
            "Relevance from 0 to 1; hits are sorted by it, highest first, except that a "
            "client found by name or email comes before the client's own documents. "
            "Clients: trigram word similarity of the best field (1: the query appears in "
            "the field, ignoring accents). For a two-word name with an exact surname, "
            "swapping two adjacent letters in a first name of at least four characters "
            "scores at least 0.8. "
            "In decision mode documents score 75% normalized expected grade plus 25% "
            "inverse square root of fusion rank. Local documents use "
            "the reranker score (sigmoid of the cross-encoder logit), or the "
            "normalized rank fusion score if the reranker is off or timed out. The two kinds "
            "are not calibrated against each other."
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
