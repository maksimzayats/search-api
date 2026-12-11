"""Role base class for domain and application errors."""


class Error(Exception):
    """Role: application error raised in core and mapped to an HTTP status by controllers.

    Example:
        `ClientNotFoundError(client_id=...)` -> caught in `ClientsController` and returned as
        HTTP 404.
    """
