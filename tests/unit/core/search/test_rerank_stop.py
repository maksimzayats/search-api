import pytest

from search_api.core.search.dtos.rerank_stop_dto import RerankStopDTO


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        pytest.param([0.9, 0, 0, 0], False, id="too-few-pairs"),
        pytest.param([0.9, 0.5, 0.01, 0.01, 0.01], True, id="three-misses"),
        pytest.param([0.9, 0.6, 0.4, 0, 0, 0], False, id="broad-query-with-a-gap"),
        pytest.param([0.89, 0, 0, 0, 0], False, id="no-confident-answer"),
        pytest.param([0.9, 0, 0.02, 0, 0], False, id="hit-at-floor-restarts-count"),
        pytest.param([0.9, 0, 0.02, 0, 0, 0], True, id="three-more-misses"),
    ],
)
def test_stop_on_a_run_of_misses_after_a_confident_answer(
    *, scores: list[float], expected: bool
) -> None:
    rule = RerankStopDTO(min_leader_score=0.9, min_hit_score=0.02)

    reached = rule.reached(scores=scores)

    assert reached is expected
