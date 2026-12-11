"""Role base class for write use-case inputs."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class Command:
    """Role: immutable use-case input that asks for a state change.

    Every write use case defines its own `*Command` next to the use case.

    Example:
        `CreateClientCommand(first_name="John", last_name="Doe",
        email="john.doe@neviswealth.com")` -> passed to `CreateClientUseCase.execute`.
    """
