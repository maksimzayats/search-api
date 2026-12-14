"""Conditions for stopping a cross-encoder partway through a ranked list."""

from dataclasses import dataclass

from search_api.core.search.field_types import RerankScore
from search_api.foundation.dto import DTO

MIN_SCORED_PASSAGES = 5
CONSECUTIVE_MISSES = 3


@dataclass(frozen=True, kw_only=True, slots=True)
class RerankStopDTO(DTO):
    """A confident answer and a run of misses allow skipping lower-ranked candidates.

    Example:
        For a leader threshold of 0.9 and a hit floor of 0.02, stop after
        [0.95, 0.3, 0.01, 0.01, 0.01]. A weaker leader needs the rest of the list.
    """

    min_leader_score: RerankScore
    min_hit_score: RerankScore

    def reached(self, *, scores: list[RerankScore]) -> bool:
        """Check the scores in fusion order, including the most recent passage."""
        # Broad requests can have another group of good matches after a gap.
        # Continue whenever at least half the candidates are plausible answers.
        misses = sum(score < self.min_hit_score for score in scores)
        return (
            len(scores) >= MIN_SCORED_PASSAGES
            and misses > len(scores) / 2
            and max(scores) >= self.min_leader_score
            and max(scores[-CONSECUTIVE_MISSES:]) < self.min_hit_score
        )
