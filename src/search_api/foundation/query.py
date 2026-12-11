"""Role base class for read-only use-case inputs."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class Query:
    """Role: immutable use-case input that asks for read-only results.

    Example:
        `SearchQuery(text="address proof", limit=10)` -> passed to `SearchUseCase.execute`.
    """
