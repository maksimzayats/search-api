"""Environment configuration for search feature flags, retrieval limits, and score cutoffs."""

from pydantic import Field, SecretStr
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
    decider_enabled: bool = Field(
        default=False,
        description="Send document passages to OpenRouter for relevance decisions.",
    )
    openrouter_api_key: SecretStr | None = Field(
        default=None, validation_alias="OPENROUTER_API_KEY"
    )
    reranker_enabled: bool = Field(
        default=True,
        description=(
            "Rerank the document candidates with the cross-encoder and drop weak ones. "
            "Off: documents keep the RRF order and score, and nothing is dropped."
        ),
    )
    reranker_early_stop_enabled: bool = Field(
        default=True,
        description="Allow the reranker to stop after a confident hit and consecutive misses.",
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
        default=0.15,
        ge=0,
        le=1,
        description="Reranker score from which a document is always a hit.",
    )
    min_ambiguous_leader_score: float = Field(
        default=0.04,
        ge=0,
        le=1,
        description=(
            "Minimum best score when another document scores at least half as much. "
            "Set to zero to disable the extra check."
        ),
    )
    min_agreement_leader_score: float = Field(
        default=0.04,
        ge=0,
        le=1,
        description="Minimum best score when full-text and vector search both found the leader.",
    )
    min_vector_only_leader_score: float = Field(
        default=0.045,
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
        default=0.02,
        ge=0,
        le=1,
        description=(
            "Lowest reranker score of a weak document hit. A document between this score and "
            "min_rerank_score is a hit only if it is also close to the best document (see "
            "min_weak_rerank_ratio). This floor applies to every weak hit."
        ),
    )
    min_weak_rerank_ratio: float = Field(
        default=0.25,
        ge=0,
        le=1,
        description=(
            "With at most one strong hit, a weak hit needs this share of the best "
            "score. A 0.05 hit can accompany a 0.08 leader but falls below the cut "
            "next to a 0.9 leader."
        ),
    )
    min_multi_hit_rerank_ratio: float = Field(
        default=0.05,
        ge=0,
        le=1,
        description=(
            "With two or more strong hits, lower the weak hit ratio to at most this share "
            "of the best score. The absolute minimum still applies."
        ),
    )
