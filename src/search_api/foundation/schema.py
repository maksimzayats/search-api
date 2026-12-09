from pydantic import BaseModel, ConfigDict


class Schema(BaseModel):
    """Role: HTTP request or response body.

    Example:
        class ClientResponseSchema(Schema): ...
    """

    model_config = ConfigDict(extra="forbid")
