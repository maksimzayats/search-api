"""Shared SQLAlchemy declarative base and constraint naming convention."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

from search_api.foundation.model import Model

# Fixed names for indexes and constraints. Repositories match database errors by these names,
# and Alembic migrations use the same names.
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class PostgresModel(DeclarativeBase, Model):
    """Base class of all ORM models. Its metadata lists every table for Alembic.

    Example:
        `DocumentModel(PostgresModel)` registers the `documents` table on
        `PostgresModel.metadata`, and its FK to `clients.id` automatically gets the name
        `"fk_documents_client_id_clients"`.
    """

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
