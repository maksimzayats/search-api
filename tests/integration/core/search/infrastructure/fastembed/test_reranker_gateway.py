import logging
from collections.abc import AsyncIterator

import pytest

from search_api.core.search.infrastructure.fastembed.reranker_gateway import (
    FastembedRerankerGateway,
)
from search_api.core.search.infrastructure.fastembed.reranker_model import (
    FastembedRerankerModel,
    FastembedRerankerModelResource,
)
from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.core.shared.infrastructure.fastembed.fastembed_settings import FastembedSettings
from tests._support.fixed_provider import FixedProvider

UTILITY_BILL = (
    "Utility bill, March 2026\n\nElectricity bill for a London flat; usable as proof of "
    "address.\n\nElectricity bill for 12 Baker Street, London. Amount due: 84.20 GBP."
)
PASSPORT = (
    "Passport copy\n\nCopy of the client's UK passport; proof of identity.\n\n"
    "Passport number 123456789. Name: John Doe. Nationality: British."
)
PORTFOLIO_REVIEW = (
    "Portfolio review 2026\n\nAnnual review of the client's investments.\n\n"
    "The portfolio holds 60% equities and 40% bonds. Return this year: 6.1%."
)
MIN_RERANK_SCORE = SearchSettings.model_construct().min_rerank_score


@pytest.fixture(scope="module")
async def reranker_model() -> AsyncIterator[FastembedRerankerModel]:
    """Return the real default reranker, loaded once for this module (about 1 GB)."""
    async with FastembedRerankerModelResource(
        _reranker_settings=RerankerSettings.model_construct(),
        _fastembed_settings=FastembedSettings.model_construct(),
    ) as model:
        yield model


def _gateway(*, model: FastembedRerankerModel, timeout_seconds: float) -> FastembedRerankerGateway:
    return FastembedRerankerGateway(
        _settings=RerankerSettings.model_construct(timeout_seconds=timeout_seconds),
        _model=FixedProvider(value_to_provide=model),
    )


@pytest.mark.slow
class TestFastembedRerankerGateway:
    async def test_address_proof_keeps_only_the_utility_bill(
        self,
        reranker_model: FastembedRerankerModel,
    ) -> None:
        gateway = _gateway(model=reranker_model, timeout_seconds=60)

        scores = await gateway.rerank(
            query="address proof",
            passages=[UTILITY_BILL, PASSPORT, PORTFOLIO_REVIEW],
        )

        assert scores is not None
        bill, passport, portfolio = scores
        assert bill >= MIN_RERANK_SCORE
        assert passport < MIN_RERANK_SCORE
        assert portfolio < MIN_RERANK_SCORE

    async def test_nonsense_scores_below_the_cut(
        self,
        reranker_model: FastembedRerankerModel,
    ) -> None:
        gateway = _gateway(model=reranker_model, timeout_seconds=60)

        scores = await gateway.rerank(
            query="xqzv blorf",
            passages=[UTILITY_BILL, PASSPORT, PORTFOLIO_REVIEW],
        )

        assert scores is not None
        assert all(0 <= score < MIN_RERANK_SCORE for score in scores)

    async def test_timeout_returns_none(
        self,
        reranker_model: FastembedRerankerModel,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        gateway = _gateway(model=reranker_model, timeout_seconds=0.000_001)
        caplog.set_level(logging.WARNING)

        scores = await gateway.rerank(query="address proof", passages=[UTILITY_BILL] * 10)

        assert scores is None
        assert "Reranker timed out" in caplog.text


@pytest.mark.slow
class TestFastembedRerankerModelResource:
    async def test_loads_the_fallback_model_when_the_model_fails(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        settings = RerankerSettings.model_construct(
            model="unknown/not-a-reranker",
            fallback_model="Xenova/ms-marco-MiniLM-L-6-v2",  # Small: about 80 MB.
        )
        caplog.set_level(logging.WARNING)

        async with FastembedRerankerModelResource(
            _reranker_settings=settings,
            _fastembed_settings=FastembedSettings.model_construct(),
        ) as model:
            logits = list(model.rerank(query="address proof", documents=[UTILITY_BILL]))

        assert len(logits) == 1
        assert "Reranker unknown/not-a-reranker failed to load (ValueError)" in caplog.text

    async def test_raises_without_a_fallback_model(self) -> None:
        settings = RerankerSettings.model_construct(
            model="unknown/not-a-reranker",
            fallback_model=None,
        )

        with pytest.raises(ValueError, match="not-a-reranker"):
            async with FastembedRerankerModelResource(
                _reranker_settings=settings,
                _fastembed_settings=FastembedSettings.model_construct(),
            ):
                pass
