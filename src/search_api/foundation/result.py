"""Role base class for use-case return values."""

from pydantic import BaseModel, ConfigDict


class Result(BaseModel):
    """Role: the one output of a use case. Each use case defines its own Result.

    Put fields straight on the Result. Use a DTO only for a shape needed a second time,
    and put collections in a field, for example `hits: list[SearchHitDTO]`.

    Example:
        `SearchUseCase.execute(...)` -> `SearchResult(hits=[SearchHitDTO(...), ...])`.
    """

    # Frozen and extra="forbid" catch accidental mutation or misspelled fields early.
    model_config = ConfigDict(frozen=True, extra="forbid")
