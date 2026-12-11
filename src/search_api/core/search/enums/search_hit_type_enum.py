"""Enumeration distinguishing client hits from document hits in `GET /search`."""

from search_api.foundation.enumeration import Enum


class SearchHitTypeEnum(Enum):
    """Kind of object that a search hit points to.

    Example:
        `SearchHitTypeEnum.CLIENT` -> `"client"` (hit has `document=None`).
        `SearchHitTypeEnum.DOCUMENT` -> `"document"` (hit carries `document` and its owner).
    """

    CLIENT = "client"
    DOCUMENT = "document"
