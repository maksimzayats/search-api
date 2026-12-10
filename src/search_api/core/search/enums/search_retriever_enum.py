from search_api.foundation.enumeration import Enum


class SearchRetrieverEnum(Enum):
    """Retriever that found a search hit."""

    TRIGRAM = "trigram"  # Clients: pg_trgm word similarity over name, email, description.
    FULL_TEXT = "full_text"  # Document chunks: Postgres full-text search.
    VECTOR = "vector"  # Document chunks: pgvector cosine similarity of embeddings.
