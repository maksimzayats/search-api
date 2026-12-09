from search_api.foundation.enumeration import Enum


class SearchResultTypeEnum(Enum):
    """Kind of object that a search result points to.

    Example:
        SearchResultTypeEnum.CLIENT
    """

    CLIENT = "client"
    DOCUMENT = "document"
