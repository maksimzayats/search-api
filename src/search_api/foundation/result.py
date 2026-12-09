from pydantic import BaseModel, ConfigDict


class Result(BaseModel):
    """Role: the one output of a use case. Each use case defines its own Result.

    Put fields straight on the Result. Use a DTO only for a shape needed a second time,
    and put collections in a field, for example `hits: list[SearchHitDTO]`.

    Example:
        class CreateClientResult(Result):
            client: ClientDTO
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
