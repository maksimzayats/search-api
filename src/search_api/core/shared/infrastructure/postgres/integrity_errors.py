"""Helper for extracting the violated Postgres constraint name from SQLAlchemy errors."""

from asyncpg.exceptions import IntegrityConstraintViolationError
from sqlalchemy.exc import IntegrityError


def violated_constraint_name(*, error: IntegrityError) -> str | None:
    """Return the name of the index or constraint that Postgres rejected, or None.

    SQLAlchemy wraps the driver error: `error.orig` is SQLAlchemy's adapter error, and its
    `__cause__` is the asyncpg error that carries `constraint_name`. Repositories match this
    name against constants like `CLIENT_EMAIL_UNIQUE_INDEX` to raise domain errors.

    Example:
        Duplicate client email `IntegrityError` -> `"uq_clients_email_lower"`.
        Missing client FK `IntegrityError` -> `"fk_documents_client_id_clients"`.
        Unrelated error without asyncpg cause -> `None`.
    """
    driver_error = error.orig.__cause__ if error.orig is not None else None
    if isinstance(driver_error, IntegrityConstraintViolationError):
        return driver_error.constraint_name
    return None
