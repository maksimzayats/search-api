"""Role base class for shared data transfer objects."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class DTO:
    """Role: shared immutable data shape used inside Results, Commands, or between layers.

    Never returned directly by a use case; wrap DTOs inside a use-case `Result`.

    Example:
        `ClientDTO` holds a client's fields and is reused inside `CreateClientResult` and
        `GetClientResult`.
    """
