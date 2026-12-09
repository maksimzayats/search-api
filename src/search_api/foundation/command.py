from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class Command:
    """Role: use-case input that asks for a state change.

    Example:
        class CreateClientCommand(Command): ...
    """
