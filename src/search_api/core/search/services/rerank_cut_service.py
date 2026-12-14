"""Pure service deciding which reranked documents are good enough to return."""

from dataclasses import dataclass

from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import MatchedBy, RerankScore
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.foundation.service import Service


@dataclass(kw_only=True, slots=True)
class RerankCutService(Service):
    """Check whether the query has an answer before filtering the remaining hits.

    A nearby document of the wrong type can lead vector search, even with
    some matching words. Check the floor for the retrievers that found the
    leader and the floor for close scores separately. Neither floor applies
    to strong hits or when the cut is disabled.
    """

    def keeps(
        self,
        *,
        scores: list[RerankScore],
        matched_by: list[MatchedBy],
        settings: SearchSettings,
    ) -> list[bool]:
        """Return one flag per candidate in fusion order, which also breaks ties."""
        if not scores:
            return []
        # The first maximum wins ties, preserving fusion order.
        leader = max(range(len(scores)), key=scores.__getitem__)
        minimum = self._leader_cut(
            scores=scores, leader=leader, matched_by=matched_by[leader], settings=settings
        )
        best = scores[leader]
        if best < minimum:
            return [False] * len(scores)

        ratio = self._weak_hit_ratio(scores=scores, settings=settings)
        weak_cut = max(settings.min_weak_rerank_score, ratio * best)
        return [score >= settings.min_rerank_score or score >= weak_cut for score in scores]

    def _leader_cut(
        self,
        *,
        scores: list[RerankScore],
        leader: int,
        matched_by: MatchedBy,
        settings: SearchSettings,
    ) -> RerankScore:
        minimum = self._retriever_floor(matched_by=matched_by, settings=settings)
        if self._has_close_runner_up(scores=scores, leader=leader):
            minimum = max(minimum, settings.min_ambiguous_leader_score)
        # A strong hit always qualifies, even with custom floors.
        return min(settings.min_rerank_score, minimum)

    def _retriever_floor(self, *, matched_by: MatchedBy, settings: SearchSettings) -> RerankScore:
        """Apply the configured floor for the retrievers that found the leader."""
        if SearchRetrieverEnum.FULL_TEXT not in matched_by:
            return settings.min_vector_only_leader_score
        if SearchRetrieverEnum.VECTOR not in matched_by:
            return settings.min_full_text_only_leader_score
        return settings.min_agreement_leader_score

    def _has_close_runner_up(self, *, scores: list[RerankScore], leader: int) -> bool:
        half_best = scores[leader] / 2
        return any(index != leader and score >= half_best for index, score in enumerate(scores))

    def _weak_hit_ratio(self, *, scores: list[RerankScore], settings: SearchSettings) -> float:
        strong_count = sum(score >= settings.min_rerank_score for score in scores)
        if strong_count <= 1:
            return settings.min_weak_rerank_ratio
        # Multiple strong hits suggest a broad request, so allow more supporting hits.
        return min(settings.min_weak_rerank_ratio, settings.min_multi_hit_rerank_ratio)
