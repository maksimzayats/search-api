from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from search_api.foundation.settings import Settings


class FastembedSettings(BaseSettings, Settings):
    """Settings of the local embedding model, read from `SEARCH_API_FASTEMBED_*` variables."""

    model_config = SettingsConfigDict(env_prefix="SEARCH_API_FASTEMBED_")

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
