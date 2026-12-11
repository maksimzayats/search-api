"""Enumeration distinguishing client hits from document hits in `GET /search`."""

from search_api.foundation.enumeration import Enum


class SearchHitTypeEnum(Enum):
    """Kind of object that a search hit points to."""

    # The docstring above is published in /openapi.json, so the example stays in a comment:
    # CLIENT -> "client" (the hit has `document=None`).
    # DOCUMENT -> "document" (the hit carries the document and its owner).

    CLIENT = "client"
    DOCUMENT = "document"
