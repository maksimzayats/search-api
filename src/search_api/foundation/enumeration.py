"""Role base class for closed string enumerations."""

from enum import StrEnum


class Enum(StrEnum):
    """Role: closed set of string values serialized directly as JSON strings.

    Example:
        `SearchHitTypeEnum.CLIENT` serializes to `"client"` in `GET /search` responses.
    """
