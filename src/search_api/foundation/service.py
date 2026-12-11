"""Role base class for pure, reusable core services."""


class Service:
    """Role: reusable core behavior shared by use cases or tested on its own.

    Services do no HTTP or storage I/O and never import use cases or controllers.

    Example:
        `RankFusionService.fuse(...)` merges full-text and vector chunk rankings into a
        single deduplicated document list.
    """

    __slots__ = ()
