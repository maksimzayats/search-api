"""Port for turning text passages and search queries into embedding vectors."""

from abc import abstractmethod

from search_api.core.shared.field_types import Embedding, EmbeddingModelName, EmbeddingText
from search_api.foundation.gateway import Gateway


class EmbeddingGateway(Gateway):
    """Port to a text embedding model. Never call it inside a transaction.

    Passages (stored text) and queries (search input) are embedded differently: some models,
    such as bge, put an instruction in front of a query, so that a query and the passages
    that answer it get similar vectors.

    Example:
        `embed_query(text="address proof")` -> 384-float unit vector `(0.012, -0.034, ...)`.
    """

    __slots__ = ()

    @abstractmethod
    async def warm_up(self) -> None:
        """Load the model now, so that the first request does not wait for it."""

    @abstractmethod
    def model_name(self) -> EmbeddingModelName:
        """Return the name of the model, stored next to every embedding.

        Example:
            `gateway.model_name()` -> `"intfloat/multilingual-e5-small"`.
        """

    @abstractmethod
    async def embed_passages(self, *, texts: list[EmbeddingText]) -> list[Embedding]:
        r"""Return one embedding per passage, in the same order.

        Example:
            `embed_passages(texts=["Utility bill...\n\nUsable as proof of address..."])` ->
            `[(0.012, -0.034, ...)]` (one 384-float tuple per input string; `[]` -> `[]`).
        """

    @abstractmethod
    async def embed_query(self, *, text: EmbeddingText) -> Embedding:
        """Return the embedding of a search query.

        Example:
            `embed_query(text="address proof")` -> `(0.018, -0.029, ...)` (384 floats).
        """
