from search_api.foundation.enumeration import Enum


class SearchHitTypeEnum(Enum):
    """Kind of object that a search result points to.

    Example:
        SearchHitTypeEnum.CLIENT
    """

    CLIENT = "client"
    DOCUMENT = "document"
