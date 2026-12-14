"""Environment configuration for search feature flags, retrieval limits, and score cutoffs."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class SearchSettings(BaseSettings, Settings):
    """Switches and thresholds of `GET /search`, read from `SEARCH_API_SEARCH_*` variables.

    The variables may also come from a `.env` file in the working directory. Evals and tests
    compare search variants by overriding this instance in the DI container.

    Example:
        `container.add_instance(SearchSettings(reranker_enabled=False))` -> disables the
        cross-encoder so documents return in RRF order with `normalized_rrf_score`.
    """

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_SEARCH_",
        env_file=".env",
        extra="ignore",  # .env also holds variables of other settings classes.
    )

    client_search_enabled: bool = Field(
        default=True,
        description="Search clients by name, email, and description (pg_trgm).",
    )
    full_text_search_enabled: bool = Field(
        default=True,
        description="Retrieve document chunks with Postgres full-text search.",
    )
    vector_search_enabled: bool = Field(
        default=True,
        description="Retrieve document chunks by embedding similarity (pgvector).",
    )
    reranker_enabled: bool = Field(
        default=True,
        description=(
            "Rerank the document candidates with the cross-encoder and drop weak ones. "
            "Off: documents keep the RRF order and score, and nothing is dropped."
        ),
    )
    min_client_score: float = Field(
        default=0.5,
        ge=0,
        le=1,
        description=(
            "Minimum trigram word similarity of a client hit. The typo 'NevisWelth' scores "
            "0.64 against 'neviswealth.com', 'Jon Doe' 0.55 against 'John Doe'."
        ),
    )
    retriever_limit: int = Field(
        default=20,
        ge=1,
        description="Number of chunks that each document retriever returns.",
    )
    rrf_k: int = Field(
        default=60,
        ge=1,
        description="k of reciprocal rank fusion: score = sum of 1 / (k + rank).",
    )
    document_candidate_limit: int = Field(
        default=15,
        ge=1,
        description="Number of documents after fusion that go to the reranker.",
    )
    min_rerank_score: float = Field(
        default=0.1,
        ge=0,
        le=1,
        description=(
            "Reranker score from which a document is always a hit. bge-reranker-base gives a "
            "utility bill with the summary 'usable as proof of address' 0.25 for 'address "
            "proof', a passport 0.008, and nonsense 0.000."
        ),
    )
    min_vector_only_leader_score: float = Field(
        default=0.03,
        ge=0,
        le=1,
        description="Minimum best score to return documents when vector alone found the leader.",
    )
    min_full_text_only_leader_score: float = Field(
        default=0.02,
        ge=0,
        le=1,
        description="Minimum best score when full-text search alone found the leader.",
    )
    min_weak_rerank_score: float = Field(
        default=0.01,
        ge=0,
        le=1,
        description=(
            "Lowest reranker score of a weak document hit. A document between this score and "
            "min_rerank_score is a hit only if it is also close to the best document (see "
            "min_weak_rerank_ratio). The reranker scores many right documents under 0.1, and "
            "a query that nothing answers up to 0.02."
        ),
    )
    min_weak_rerank_ratio: float = Field(
        default=0.2,
        ge=0,
        le=1,
        description=(
            "A weak document hit must score at least this share of the best document's "
            "score. Next to a document at 0.9, one at 0.05 is noise; next to one at 0.08, it "
            "is the second-best answer."
        ),
    )
