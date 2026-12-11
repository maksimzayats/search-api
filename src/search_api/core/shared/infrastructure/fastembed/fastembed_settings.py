"""Environment configuration shared by local fastembed models (embeddings and reranker)."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class FastembedSettings(BaseSettings, Settings):
    """Settings of the local fastembed models, read from `SEARCH_API_FASTEMBED_*` variables.

    Both the embedding model and the reranker read `cache_dir` and `threads` from here.
    Variables may also come from a `.env` file in the working directory.

    Example:
        `SEARCH_API_FASTEMBED_CACHE_DIR=/data/models SEARCH_API_FASTEMBED_THREADS=4` ->
        stores downloaded ONNX weights under `/data/models` and caps CPU threads at 4.
    """

    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_FASTEMBED_",
        env_file=".env",
        extra="ignore",  # .env also holds variables of other settings classes.
    )

    cache_dir: str | None = Field(
        default=None,
        description=(
            "Folder for the downloaded model files. None: fastembed's default, a folder in "
            "the system temp directory. compose.yaml mounts a volume here, so the model "
            "downloads once."
        ),
    )
    threads: int | None = Field(
        default=None,
        ge=1,
        description="Number of CPU threads for the model. None: onnxruntime decides.",
    )
