"""Enumeration of client fields scored by trigram search."""

from search_api.foundation.enumeration import Enum


class ClientMatchedFieldEnum(Enum):
    """Field of a client that matched a search query best."""

    # The docstring above is published in /openapi.json, so the example stays in a comment:
    # the query "NevisWealth" against john.doe@neviswealth.com -> EMAIL ("email").

    NAME = "name"
    EMAIL = "email"
    DESCRIPTION = "description"
