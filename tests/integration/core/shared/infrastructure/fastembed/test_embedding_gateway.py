import math

import pytest
from diwire import Container

from search_api.core.shared.field_types import Embedding
from search_api.core.shared.gateways.embedding_gateway import EmbeddingGateway
from search_api.core.shared.infrastructure.fastembed.embedding_model import (
    EMBEDDING_MODEL_NAME,
)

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


@pytest.fixture
def embedding_gateway(model_container: Container) -> EmbeddingGateway:
    component = model_container.resolve(EmbeddingGateway)
    assert isinstance(component, EmbeddingGateway)
    return component


@pytest.mark.slow
async def test_passages_get_normalized_384_dimension_vectors(
    embedding_gateway: EmbeddingGateway,
) -> None:
    embeddings = await embedding_gateway.embed_passages(texts=[UTILITY_BILL, PORTFOLIO_REVIEW])

    assert embedding_gateway.model_name() == EMBEDDING_MODEL_NAME
    assert [len(embedding) for embedding in embeddings] == [384, 384]
    for embedding in embeddings:
        assert math.isclose(math.sqrt(sum(value * value for value in embedding)), 1.0, rel_tol=1e-5)


@pytest.mark.slow
@pytest.mark.parametrize(
    "text",
    [
        pytest.param("address proof", id="summary-words"),
        pytest.param("facture d'électricité", id="french-query-english-passage"),
    ],
)
async def test_query_is_closest_to_the_utility_bill(
    embedding_gateway: EmbeddingGateway,
    text: str,
) -> None:
    bill, review = await embedding_gateway.embed_passages(
        texts=[UTILITY_BILL, PORTFOLIO_REVIEW],
    )

    query = await embedding_gateway.embed_query(text=text)

    assert _cosine(first=query, second=bill) > _cosine(first=query, second=review)
