"""Port for turning text passages and search queries into embedding vectors."""

from abc import abstractmethod

from search_api.core.shared.field_types import Embedding, EmbeddingModelName, EmbeddingText
from search_api.foundation.gateway import Gateway


class EmbeddingGateway(Gateway):
    """Port to a text embedding model. Never call it inside a transaction.

    Passages (stored text) and queries (search input) are embedded differently: some models,
    such as bge, put an instruction in front of a query, so that a query and the passages
    that answer it get similar vectors.
    """

    __slots__ = ()

    @abstractmethod
    async def warm_up(self) -> None:
        """Load the model now, so that the first request does not wait for it."""

    @abstractmethod
    def model_name(self) -> EmbeddingModelName:
        """Return the name of the model, stored next to every embedding."""

    @abstractmethod
    async def embed_passages(self, *, texts: list[EmbeddingText]) -> list[Embedding]:
        """Return one embedding per passage, in the same order."""

    @abstractmethod
    async def embed_query(self, *, text: EmbeddingText) -> Embedding:
        """Return the embedding of a search query."""
