"""Environment configuration for the local cross-encoder reranker model and timeout."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class RerankerSettings(BaseSettings, Settings):
    """Settings of the local reranker, read from `SEARCH_API_RERANKER_*` variables.

    The variables may also come from a `.env` file in the working directory. The model files
    go to `SEARCH_API_FASTEMBED_CACHE_DIR`, like the embedding model.

    Example:
        `SEARCH_API_RERANKER_TIMEOUT_SECONDS=5` -> if CPU reranking takes longer than 5 s,
        `FastembedRerankerGateway.rerank` returns `None` and documents keep RRF order.
    """

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_RERANKER_",
        env_file=".env",
        extra="ignore",  # .env also holds variables of other settings classes.
    )

    model: str = Field(
        default="BAAI/bge-reranker-v2-m3-int8",
        min_length=1,
        description="fastembed cross-encoder model (about 588 MB, multilingual INT8).",
    )
    fallback_model: str | None = Field(
        default="BAAI/bge-reranker-base",
        description=(
            "Model to load if `model` fails to load (unknown name, download error). "
            "None: no fallback, the error stops the search request."
        ),
    )
    timeout_seconds: float = Field(
        default=15.0,
        gt=0,
        description=(
            "Time limit for scoring the candidates of one search. On timeout, documents keep "
            "their RRF order. By default the reranker scores up to 15 candidates."
        ),
    )
