"""Role base class for environment-backed settings objects."""


class Settings:
    """Role: configuration read from the environment, for example a database URL.

    Register a settings class with `container.add(SettingsClass, dependencies={})`, so the
    container does not try to inject the settings library's own constructor parameters.

    Example:
        `SearchSettings()` reads `SEARCH_API_SEARCH_MIN_RERANK_SCORE=0.1` from env or `.env`.
    """

    __slots__ = ()
