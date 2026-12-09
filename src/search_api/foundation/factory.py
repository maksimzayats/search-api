class Factory:
    """Role: builds an object that the container cannot build with a plain constructor.

    Register the factory with `container.add(...)`, inject it, and call its method
    explicitly, for example `create()` or `begin()`.
    """

    __slots__ = ()
