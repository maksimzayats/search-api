import pytest

from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import MatchedBy
from search_api.core.search.services.rerank_cut_service import RerankCutService
from search_api.core.search.settings.search_settings import SearchSettings

SETTINGS = SearchSettings.model_construct()
VECTOR = (SearchRetrieverEnum.VECTOR,)
FULL_TEXT = (SearchRetrieverEnum.FULL_TEXT,)
BOTH = (SearchRetrieverEnum.FULL_TEXT, SearchRetrieverEnum.VECTOR)


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        pytest.param([0.9, 0.2, 0.15], [True, True, True], id="strong-scores-always-stay"),
        pytest.param(
            [1.0, 0.15, 0.05, 0.049],
            [True, True, True, False],
            id="five-percent-with-two-strong-answers",
        ),
        pytest.param(
            [0.3, 0.15, 0.02, 0.019],
            [True, True, True, False],
            id="multiple-answers-still-need-the-absolute-floor",
        ),
        pytest.param([0.9, 0.149, 0.05], [True, False, False], id="weak-far-from-a-strong-best"),
        pytest.param([0.3, 0.09, 0.05], [True, True, False], id="weak-close-to-the-best"),
        pytest.param([0.07, 0.04, 0.01], [True, True, False], id="weak-only"),
        pytest.param([0.045], [True], id="at-the-vector-only-cut"),
        pytest.param([0.044], [False], id="just-under-the-vector-only-cut"),
        pytest.param([0.019, 0.001, 0.0], [False, False, False], id="nothing-answers"),
        pytest.param([0.03, 0.001], [False, False], id="weak-vector-leader-with-large-gap"),
        pytest.param([0.045, 0.025], [True, True], id="admit-weaker-runner-up"),
        pytest.param([0.4, 0.1, 0.099], [True, True, False], id="quarter-of-best"),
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
        matched_by=[VECTOR] * len(scores),
        settings=SETTINGS,
    )

    assert keeps == expected


@pytest.mark.parametrize(
    ("leader", "scores", "expected"),
    [
        pytest.param(FULL_TEXT, [0.03, 0.014], [True, False], id="clear-keyword-leader"),
        pytest.param(FULL_TEXT, [0.03, 0.015], [False, False], id="runner-up-at-half"),
        pytest.param(FULL_TEXT, [0.03, 0.03], [False, False], id="weak-tie"),
        pytest.param(FULL_TEXT, [0.04, 0.04], [True, True], id="tie-at-ambiguous-cut"),
        pytest.param(BOTH, [0.039, 0.001], [False, False], id="weak-agreement-with-large-gap"),
        pytest.param(BOTH, [0.04, 0.001], [True, False], id="at-agreement-cut"),
        pytest.param(VECTOR, [0.04, 0.001], [False, False], id="no-lexical-support"),
    ],
)
def test_leader_must_clear_its_retriever_floor_and_the_ambiguity_check(
    rerank_cut_service: RerankCutService,
    leader: MatchedBy,
    scores: list[float],
    expected: list[bool],
) -> None:
    keeps = rerank_cut_service.keeps(scores=scores, matched_by=[leader, BOTH], settings=SETTINGS)

    assert keeps == expected


def test_weak_level_is_off_when_its_cut_equals_the_strong_cut(
    rerank_cut_service: RerankCutService,
) -> None:
    keeps = rerank_cut_service.keeps(
        scores=[0.09, 0.07],
        matched_by=[BOTH, BOTH],
        settings=SearchSettings.model_construct(min_weak_rerank_score=0.15),
    )

    assert keeps == [False, False]


def test_position_in_the_list_does_not_matter(rerank_cut_service: RerankCutService) -> None:
    keeps = rerank_cut_service.keeps(
        scores=[0.04, 0.9, 0.2],
        matched_by=[VECTOR, BOTH, FULL_TEXT],
        settings=SETTINGS,
    )

    assert keeps == [False, True, True]


@pytest.mark.parametrize(
    ("leader", "expected"),
    [
        pytest.param(VECTOR, [False, False], id="semantic-neighbor-alone"),
        pytest.param(FULL_TEXT, [False, False], id="word-match-alone"),
        pytest.param(BOTH, [True, True], id="retrievers-agree"),
    ],
)
def test_the_best_score_decides_whether_the_search_has_an_answer(
    rerank_cut_service: RerankCutService, leader: MatchedBy, expected: list[bool]
) -> None:
    settings = SearchSettings.model_construct(
        min_vector_only_leader_score=0.05, min_full_text_only_leader_score=0.05
    )
    scores = [0.025, 0.045]

    keeps = rerank_cut_service.keeps(scores=scores, matched_by=[BOTH, leader], settings=settings)

    assert keeps == expected


def test_full_text_leader_at_the_threshold_admits_close_scores(
    rerank_cut_service: RerankCutService,
) -> None:
    scores = [0.04, 0.02, 0.019]

    keeps = rerank_cut_service.keeps(
        scores=scores, matched_by=[FULL_TEXT, VECTOR, BOTH], settings=SETTINGS
    )

    assert keeps == [True, True, False]


def test_zero_cut_disables_the_leader_check(rerank_cut_service: RerankCutService) -> None:
    settings = SearchSettings.model_construct(min_rerank_score=0.0)

    keeps = rerank_cut_service.keeps(
        scores=[0.001, 0.001], matched_by=[VECTOR, BOTH], settings=settings
    )

    assert keeps == [True, True]


def test_agreement_does_not_rescue_an_unrelated_leader(
    rerank_cut_service: RerankCutService,
) -> None:
    scores = [0.033, 0.021]

    keeps = rerank_cut_service.keeps(scores=scores, matched_by=[BOTH, BOTH], settings=SETTINGS)

    assert keeps == [False, False]


def test_ambiguous_leader_check_can_be_disabled(rerank_cut_service: RerankCutService) -> None:
    settings = SearchSettings.model_construct(min_ambiguous_leader_score=0.0)

    keeps = rerank_cut_service.keeps(
        scores=[0.03, 0.02], matched_by=[FULL_TEXT, BOTH], settings=settings
    )

    assert keeps == [True, True]


def test_single_retriever_floor_also_applies_to_a_close_pair(
    rerank_cut_service: RerankCutService,
) -> None:
    settings = SearchSettings.model_construct(min_vector_only_leader_score=0.06)

    keeps = rerank_cut_service.keeps(
        scores=[0.05, 0.04], matched_by=[VECTOR, FULL_TEXT], settings=settings
    )

    assert keeps == [False, False]
