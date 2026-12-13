"""SQLAlchemy ORM model for the `clients` table."""

from uuid import UUID

from sqlalchemy import Computed, Index, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from search_api.core.shared.infrastructure.postgres.postgres_model import PostgresModel

# Unique index on lower(email): one client per email, compared case-insensitively.
# PostgresClientRepository turns a violation into ClientEmailAlreadyExistsError.
CLIENT_EMAIL_UNIQUE_INDEX = "uq_clients_email_lower"


class ClientModel(PostgresModel):
    """Row of the `clients` table. Maps to `ClientEntity` in `PostgresClientRepository`.

    Enforces case-insensitive email uniqueness via `uq_clients_email_lower`.

    Example:
        Row `(id=8d0c1a52-..., first_name="John", last_name="Doe",
        email="john.doe@neviswealth.com", description="Retired engineer.",
        social_links=["https://www.linkedin.com/in/johndoe"])`.
    """

    __tablename__ = "clients"
    __table_args__ = (
        Index(CLIENT_EMAIL_UNIQUE_INDEX, text("lower(email)"), unique=True),
        Index("ix_clients_profile_tsv", "profile_tsv", postgresql_using="gin"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(320))
    description: Mapped[str | None] = mapped_column(Text)
    social_links: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    profile_tsv: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "advisor_terms(first_name || ' ' || last_name || ' ' || email) "
            "|| setweight(advisor_terms(coalesce(description, '')), 'C')",
            persisted=True,
        ),
        deferred=True,
    )
