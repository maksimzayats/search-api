from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class DTO:
    """Role: shared data shape used inside Results and Commands. Never a use case return.

    Example:
        class ClientDTO(DTO): ...
    """
