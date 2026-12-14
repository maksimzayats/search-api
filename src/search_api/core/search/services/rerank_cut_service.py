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
        """Return one flag per candidate in fusion order, which also breaks ties.

        Example:
            With scores [0.03, 0.01], keep the leader if only full-text search
            found it. When vector search found it too, neither score qualifies.
        """
        if not scores:
            return []
        leader = max(range(len(scores)), key=scores.__getitem__)
        best = scores[leader]
        minimum = self._minimum_leader_score(matched_by=matched_by[leader], settings=settings)
        if self._has_close_runner_up(scores=scores, leader=leader):
            minimum = max(minimum, settings.min_ambiguous_leader_score)
        if best < min(settings.min_rerank_score, minimum):
            return [False] * len(scores)

        ratio = settings.min_weak_rerank_ratio
        # Multiple strong results suggest a broad request such as a document type.
        # Allow more supporting hits without changing admission of the first result.
        if sum(score >= settings.min_rerank_score for score in scores) > 1:
            ratio = min(ratio, settings.min_multi_hit_rerank_ratio)
        weak_cut = max(settings.min_weak_rerank_score, ratio * best)
        return [score >= settings.min_rerank_score or score >= weak_cut for score in scores]

    def _has_close_runner_up(self, *, scores: list[RerankScore], leader: int) -> bool:
        """Count ties as close, regardless of which candidate appeared first."""
        return any(
            score >= scores[leader] / 2 for index, score in enumerate(scores) if index != leader
        )

    def _minimum_leader_score(
        self, *, matched_by: MatchedBy, settings: SearchSettings
    ) -> RerankScore:
        """Apply the configured floor for the retrievers that found the leader."""
        if SearchRetrieverEnum.FULL_TEXT not in matched_by:
            return settings.min_vector_only_leader_score
        if SearchRetrieverEnum.VECTOR not in matched_by:
            return settings.min_full_text_only_leader_score
        return settings.min_agreement_leader_score
