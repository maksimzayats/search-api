"""Enable unaccent, so client search ignores accents.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Enable unaccent: client search compares names without accents (Böttcher = Bottcher)."""
    # A contrib extension that the Postgres and pgvector images ship.
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")


def downgrade() -> None:
    """Nothing to undo. The extension stays installed, like vector and pg_trgm."""
