"""Index document and owner fields for lexical retrieval.

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Generate each vector on its source row, including rows already in the book."""
    op.execute("CREATE TEXT SEARCH CONFIGURATION advisor_english (COPY = english)")
    op.execute("""
        ALTER TEXT SEARCH CONFIGURATION advisor_english
        ALTER MAPPING FOR word, hword, hword_part WITH unaccent, english_stem
    """)
    # Preserve decimal points but remove grouping commas in amounts like 10,177.11.
    op.execute("""
        CREATE FUNCTION advisor_terms(source_text text) RETURNS tsvector
        LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
        RETURN to_tsvector('advisor_english',
            regexp_replace(source_text, '(?<=[0-9]),(?=[0-9]{3}([^0-9]|$))', '', 'g'))
    """)
    op.execute("""
        ALTER TABLE document_chunks ALTER COLUMN content_tsv
        SET EXPRESSION AS (advisor_terms(content))
    """)
    op.execute("""
        ALTER TABLE documents ADD COLUMN header_tsv tsvector GENERATED ALWAYS AS (
            setweight(advisor_terms(title), 'A') || advisor_terms(coalesce(summary, ''))
        ) STORED NOT NULL
    """)
    op.execute("""
        ALTER TABLE clients ADD COLUMN profile_tsv tsvector GENERATED ALWAYS AS (
            advisor_terms(first_name || ' ' || last_name || ' ' || email)
            || setweight(advisor_terms(coalesce(description, '')), 'C')
        ) STORED NOT NULL
    """)
    op.create_index("ix_documents_header_tsv", "documents", ["header_tsv"], postgresql_using="gin")
    op.create_index("ix_clients_profile_tsv", "clients", ["profile_tsv"], postgresql_using="gin")


def downgrade() -> None:
    """Restore the original English body index."""
    op.drop_column("clients", "profile_tsv")
    op.drop_column("documents", "header_tsv")
    op.execute("""
        ALTER TABLE document_chunks ALTER COLUMN content_tsv
        SET EXPRESSION AS (to_tsvector('english'::regconfig, content))
    """)
    op.execute("DROP FUNCTION advisor_terms(text)")
    op.execute("DROP TEXT SEARCH CONFIGURATION advisor_english")
