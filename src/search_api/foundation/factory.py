"""Role base class for factories that assemble non-trivial objects."""


class Factory:
    """Role: builds an object that the container cannot build with a plain constructor.

    Register the factory with `container.add(...)`, inject it, and call its method
    explicitly, for example `create()` or `begin()`.

    Example:
        `FastAPIFactory.create(lifespan=lifespan)` -> returns a configured `FastAPI` app with
        routes registered and OpenAPI schema names normalized.
    """

    __slots__ = ()
