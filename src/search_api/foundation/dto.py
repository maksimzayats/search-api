from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class DTO:
    """Role: data that a use case returns.

    Example:
        class ClientDTO(DTO): ...
    """
