"""Conditions for stopping a cross-encoder partway through a ranked list."""

from dataclasses import dataclass

from search_api.core.search.field_types import RerankScore
from search_api.foundation.dto import DTO

MIN_SCORED_PASSAGES = 5
CONSECUTIVE_MISSES = 3


@dataclass(frozen=True, kw_only=True, slots=True)
class RerankStopDTO(DTO):
    """A confident answer and a run of misses allow skipping lower-ranked candidates."""

    min_leader_score: RerankScore
    min_hit_score: RerankScore

    def reached(self, *, scores: list[RerankScore]) -> bool:
        """Check the scores in fusion order, including the most recent passage."""
        if len(scores) < MIN_SCORED_PASSAGES:
            return False

        # A broad request can have another group of good matches after a gap.
        misses = sum(score < self.min_hit_score for score in scores)
        if misses <= len(scores) / 2:
            return False

        has_confident_leader = max(scores) >= self.min_leader_score
        recent_scores = scores[-CONSECUTIVE_MISSES:]
        all_recent_missed = max(recent_scores) < self.min_hit_score
        return has_confident_leader and all_recent_missed
