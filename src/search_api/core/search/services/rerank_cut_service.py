"""Pure service deciding which reranked documents are good enough to return."""

from dataclasses import dataclass

from search_api.core.search.enums.search_retriever_enum import SearchRetrieverEnum
from search_api.core.search.field_types import MatchedBy, RerankScore
from search_api.core.search.settings.search_settings import SearchSettings
from search_api.foundation.service import Service


@dataclass(kw_only=True, slots=True)
class RerankCutService(Service):
    """Check whether the query has an answer before filtering the remaining hits.

    A weak leader needs support from retrieval. Both retrievers finding it is
    stronger evidence than a word match alone. Vector search always supplies
    neighbors, even for nonsense, so vector-only leaders need the highest score.
    Strong scores bypass this check, including when the cut is disabled.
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
            Scores [0.018, 0.012] keep both documents if both retrievers found the
            leader. With only a vector match on the leader, neither stays.
        """
        if not scores:
            return []
        leader = max(range(len(scores)), key=scores.__getitem__)
        best = scores[leader]
        minimum = self._minimum_leader_score(matched_by=matched_by[leader], settings=settings)
        if best < min(settings.min_rerank_score, minimum):
            return [False] * len(scores)

        weak_cut = max(settings.min_weak_rerank_score, settings.min_weak_rerank_ratio * best)
        return [score >= settings.min_rerank_score or score >= weak_cut for score in scores]

    def _minimum_leader_score(
        self, *, matched_by: MatchedBy, settings: SearchSettings
    ) -> RerankScore:
        """Require more confidence when only one retriever found the best document."""
        if SearchRetrieverEnum.FULL_TEXT not in matched_by:
            return settings.min_vector_only_leader_score
        if SearchRetrieverEnum.VECTOR not in matched_by:
            return settings.min_full_text_only_leader_score
        return settings.min_weak_rerank_score
