from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class Query:
    """Role: use-case input that asks for read-only results.

    Example:
        class SearchQuery(Query): ...
    """
