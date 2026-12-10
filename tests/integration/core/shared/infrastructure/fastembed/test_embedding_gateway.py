import math
from collections.abc import AsyncIterator

import pytest

from search_api.core.shared.field_types import Embedding
from search_api.core.shared.infrastructure.fastembed.embedding_gateway import (
    FastembedEmbeddingGateway,
)
from search_api.core.shared.infrastructure.fastembed.embedding_model import (
    EMBEDDING_MODEL_NAME,
    FastembedEmbeddingModelResource,
)
from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings
from tests._support.fixed_provider import FixedProvider

UTILITY_BILL = (
    "Utility bill, March 2026\n\nElectricity bill for a London flat; usable as proof of "
    "address.\n\nElectricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."
)
PORTFOLIO_REVIEW = (
    "Portfolio review 2026\n\nAnnual review of the client's investments.\n\n"
    "The portfolio holds 60% equities and 40% bonds. Return this year: 6.1%."
)


def _cosine(*, first: Embedding, second: Embedding) -> float:
    """Return the cosine similarity. The vectors have length 1, so it is the dot product."""
    return sum(a * b for a, b in zip(first, second, strict=True))


@pytest.fixture(scope="module")
async def embedding_gateway() -> AsyncIterator[FastembedEmbeddingGateway]:
    """Return the real gateway with the real model, loaded once for this module."""
    async with FastembedEmbeddingModelResource(_settings=FastembedSettings()) as model:
        yield FastembedEmbeddingGateway(_model=FixedProvider(value_to_provide=model))


@pytest.mark.slow
class TestFastembedEmbeddingGateway:
    async def test_passages_get_normalized_384_dimension_vectors(
        self,
        embedding_gateway: FastembedEmbeddingGateway,
    ) -> None:
        embeddings = await embedding_gateway.embed_passages(texts=[UTILITY_BILL, PORTFOLIO_REVIEW])

        assert embedding_gateway.model_name() == EMBEDDING_MODEL_NAME
        assert [len(embedding) for embedding in embeddings] == [384, 384]
        for embedding in embeddings:
            assert math.isclose(
                math.sqrt(sum(value * value for value in embedding)), 1.0, rel_tol=1e-5
            )

    async def test_query_with_summary_words_is_closest_to_the_utility_bill(
        self,
        embedding_gateway: FastembedEmbeddingGateway,
    ) -> None:
        bill, review = await embedding_gateway.embed_passages(
            texts=[UTILITY_BILL, PORTFOLIO_REVIEW],
        )

        query = await embedding_gateway.embed_query(text="address proof")

        assert _cosine(first=query, second=bill) > _cosine(first=query, second=review)
