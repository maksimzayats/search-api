import logging

import pytest
from diwire import Container

from search_api.core.search.gateways.reranker_gateway import RerankerGateway
from search_api.core.search.infrastructure.fastembed.reranker_settings import RerankerSettings
from search_api.core.search.settings.search_settings import SearchSettings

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
UNKNOWN_MODEL = "unknown/not-a-reranker"


@pytest.fixture
def gateway(model_container: Container) -> RerankerGateway:
    model_container.add_instance(RerankerSettings.model_construct(timeout_seconds=60))
    component = model_container.resolve(RerankerGateway)
    assert isinstance(component, RerankerGateway)
    return component


@pytest.fixture
def timeout_gateway(model_container: Container) -> RerankerGateway:
    model_container.add_instance(RerankerSettings.model_construct(timeout_seconds=0.000_001))
    component = model_container.resolve(RerankerGateway)
    assert isinstance(component, RerankerGateway)
    return component


@pytest.fixture
def unknown_model_gateway_with_fallback(model_container: Container) -> RerankerGateway:
    model_container.add_instance(
        RerankerSettings.model_construct(
            model=UNKNOWN_MODEL, fallback_model="Xenova/ms-marco-MiniLM-L-6-v2"
        )
    )
    component = model_container.resolve(RerankerGateway)
    assert isinstance(component, RerankerGateway)
    return component


@pytest.fixture
def unknown_model_gateway_without_fallback(model_container: Container) -> RerankerGateway:
    model_container.add_instance(
        RerankerSettings.model_construct(model=UNKNOWN_MODEL, fallback_model=None)
    )
    component = model_container.resolve(RerankerGateway)
    assert isinstance(component, RerankerGateway)
    return component


@pytest.mark.slow
async def test_address_proof_keeps_only_the_utility_bill(
    gateway: RerankerGateway,
) -> None:
    scores = await gateway.rerank(
        query="address proof",
        passages=[UTILITY_BILL, PASSPORT, PORTFOLIO_REVIEW],
    )

    assert scores is not None
    bill, passport, portfolio = scores
    assert bill >= MIN_RERANK_SCORE
    assert passport < MIN_RERANK_SCORE
    assert portfolio < MIN_RERANK_SCORE


@pytest.mark.slow
async def test_french_query_ranks_an_english_utility_bill_first(gateway: RerankerGateway) -> None:
    passages = [PASSPORT, UTILITY_BILL, PORTFOLIO_REVIEW]

    scores = await gateway.rerank(query="facture d'électricité", passages=passages)

    assert scores is not None
    passport, bill, portfolio = scores
    assert bill > max(passport, portfolio)
    assert bill >= SearchSettings.model_construct().min_weak_rerank_score


@pytest.mark.slow
async def test_nonsense_scores_below_the_cut(
    gateway: RerankerGateway,
) -> None:
    scores = await gateway.rerank(
        query="xqzv blorf",
        passages=[UTILITY_BILL, PASSPORT, PORTFOLIO_REVIEW],
    )

    assert scores is not None
    assert all(0 <= score < MIN_RERANK_SCORE for score in scores)


@pytest.mark.slow
async def test_timeout_returns_none(
    timeout_gateway: RerankerGateway,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)

    scores = await timeout_gateway.rerank(query="address proof", passages=[UTILITY_BILL] * 10)

    assert scores is None
    assert "Reranker timed out" in caplog.text


@pytest.mark.slow
async def test_loads_the_fallback_model_when_the_model_fails(
    unknown_model_gateway_with_fallback: RerankerGateway, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)

    scores = await unknown_model_gateway_with_fallback.rerank(
        query="address proof", passages=[UTILITY_BILL]
    )

    assert scores is not None
    assert len(scores) == 1
    assert "Reranker unknown/not-a-reranker failed to load (ValueError)" in caplog.text


@pytest.mark.slow
async def test_raises_without_a_fallback_model(
    unknown_model_gateway_without_fallback: RerankerGateway,
) -> None:
    with pytest.raises(ValueError, match="not-a-reranker"):
        await unknown_model_gateway_without_fallback.warm_up()
