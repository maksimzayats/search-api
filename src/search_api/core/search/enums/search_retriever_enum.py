"""Enumeration of the three retrieval methods reported in `SearchHitDTO.matched_by`."""

from search_api.foundation.enumeration import Enum


class SearchRetrieverEnum(Enum):
    """Retriever that found a search hit."""

    # The docstring above is published in /openapi.json, so the example stays in a comment:
    # a document found by both keyword and semantic search reports
    # `matched_by=(SearchRetrieverEnum.FULL_TEXT, SearchRetrieverEnum.VECTOR)`.

    TRIGRAM = "trigram"  # Clients: pg_trgm word similarity over name, email, description.
    FULL_TEXT = "full_text"  # Document chunks: Postgres full-text search.
    VECTOR = "vector"  # Document chunks: pgvector cosine similarity of embeddings.
