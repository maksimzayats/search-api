from search_api.foundation.enumeration import Enum


class ClientMatchedFieldEnum(Enum):
    """Field of a client that matched a search query best."""

    NAME = "name"
    EMAIL = "email"
    DESCRIPTION = "description"
