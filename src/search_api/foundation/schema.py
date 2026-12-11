"""Role base class for FastAPI HTTP request and response models."""

from pydantic import BaseModel, ConfigDict


class Schema(BaseModel):
    """Role: HTTP request or response body validated by Pydantic.

    Unknown JSON fields are rejected (`extra="forbid"`), returning HTTP 422.

    Example:
        `POST /clients` with `{"first_name": "John", ..., "typo": 1}` -> HTTP 422.
    """

    model_config = ConfigDict(extra="forbid")
