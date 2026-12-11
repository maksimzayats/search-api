"""Enumeration of client fields scored by trigram search."""

from search_api.foundation.enumeration import Enum


class ClientMatchedFieldEnum(Enum):
    """Field of a client that matched a search query best.

    Example:
        Query `"NevisWealth"` against `john.doe@neviswealth.com` ->
        `ClientMatchedFieldEnum.EMAIL` (`"email"`).
    """

    NAME = "name"
    EMAIL = "email"
    DESCRIPTION = "description"
