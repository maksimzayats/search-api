from datetime import date

import pytest
from diwire import Container

from search_api.core.search.gateways.decider_gateway import DeciderGateway
from search_api.core.search.infrastructure.openrouter.decider_gateway import (
    DAILY_CALL_LIMIT,
    OpenRouterDeciderGateway,
)


@pytest.fixture
def decider(app_container: Container) -> OpenRouterDeciderGateway:
    gateway = app_container.resolve(DeciderGateway)
    assert isinstance(gateway, OpenRouterDeciderGateway)
    return gateway


def test_budget_reserves_whole_batches_and_resets_next_day(
    decider: OpenRouterDeciderGateway,
) -> None:
    today = date(2026, 12, 15)
    tomorrow = date(2026, 12, 16)
    assert decider.reserve(today=today, calls=DAILY_CALL_LIMIT - 1)

    declined = decider.reserve(today=today, calls=2)

    assert not declined
    assert decider.reserve(today=today, calls=1)
    assert not decider.reserve(today=today, calls=1)
    assert decider.reserve(today=tomorrow, calls=10)


async def test_missing_key_logs_local_fallback(
    decider: OpenRouterDeciderGateway, caplog: pytest.LogCaptureFixture
) -> None:
    scores = await decider.decide(query="address proof", passages=["March bill"])

    assert scores is None
    assert "using local ranking" in caplog.text
