from pydantic import BaseModel, ConfigDict


class Schema(BaseModel):
    """Role: HTTP request or response body."""

    model_config = ConfigDict(extra="forbid")
