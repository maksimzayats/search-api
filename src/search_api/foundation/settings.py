class Settings:
    """Role: configuration read from the environment, for example a database URL.

    Register a settings class with `container.add(SettingsClass, dependencies={})`, so the
    container does not try to inject the settings library's own constructor parameters.
    """

    __slots__ = ()
