class Error(Exception):
    """Role: application error that the HTTP layer maps to a status code.

    Example:
        class ClientNotFoundError(Error): ...
    """
