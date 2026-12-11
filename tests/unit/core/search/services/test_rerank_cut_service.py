import pytest

from search_api.core.search.services.rerank_cut_service import RerankCutService
from search_api.core.search.settings.search_settings import SearchSettings

SETTINGS = SearchSettings.model_construct()


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        pytest.param([0.9, 0.2, 0.11], [True, True, True], id="strong-scores-always-stay"),
        pytest.param([0.9, 0.09, 0.05], [True, False, False], id="weak-far-from-a-strong-best"),
        pytest.param([0.3, 0.09, 0.05], [True, True, False], id="weak-close-to-the-best"),
        pytest.param([0.07, 0.04, 0.01], [True, True, False], id="weak-only"),
        pytest.param([0.03], [True], id="at-the-weak-cut"),
        pytest.param([0.029], [False], id="just-under-the-weak-cut"),
        pytest.param([0.02, 0.001, 0.0], [False, False, False], id="nothing-answers"),
        pytest.param([], [], id="no-candidates"),
    ],
)
def test_keeps_strong_scores_and_weak_scores_close_to_the_best(
    rerank_cut_service: RerankCutService,
    scores: list[float],
    expected: list[bool],
) -> None:
    keeps = rerank_cut_service.keeps(
        scores=scores,
        min_score=SETTINGS.min_rerank_score,
        min_weak_score=SETTINGS.min_weak_rerank_score,
        min_weak_ratio=SETTINGS.min_weak_rerank_ratio,
    )

    assert keeps == expected


def test_weak_level_is_off_when_its_cut_equals_the_strong_cut(
    rerank_cut_service: RerankCutService,
) -> None:
    keeps = rerank_cut_service.keeps(
        scores=[0.09, 0.07],
        min_score=0.1,
        min_weak_score=0.1,
        min_weak_ratio=0.25,
    )

    assert keeps == [False, False]


def test_position_in_the_list_does_not_matter(rerank_cut_service: RerankCutService) -> None:
    keeps = rerank_cut_service.keeps(
        scores=[0.05, 0.9, 0.2],
        min_score=0.1,
        min_weak_score=0.03,
        min_weak_ratio=0.25,
    )

    assert keeps == [False, True, True]
