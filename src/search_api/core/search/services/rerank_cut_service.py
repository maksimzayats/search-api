"""Pure service deciding which reranked documents are good enough to return."""

from dataclasses import dataclass

from search_api.core.search.field_types import RerankScore
from search_api.foundation.service import Service


@dataclass(kw_only=True, slots=True)
class RerankCutService(Service):
    """Decide, from the reranker scores of one search, which documents stay in the result.

    One fixed cut does not work for `bge-reranker-base`: it scores a clear match 0.3 to 0.99,
    but many right documents only 0.03 to 0.1, and the best document of a query that nothing
    answers up to 0.02. So there are two levels:

    - Strong: a score of `min_score` or more always stays.
    - Weak: a score of `min_weak_score` or more stays only if it is at least
      `min_weak_ratio` of the best score of this search. Next to a strong match a weak
      document is noise; without one it is the best answer there is.

    Pure: no I/O.

    Example (`min_score=0.1`, `min_weak_score=0.03`, `min_weak_ratio=0.25`):
        `[0.9, 0.2, 0.05]` -> `[True, True, False]` (0.05 is under a quarter of 0.9).
        `[0.07, 0.04, 0.01]` -> `[True, True, False]` (0.01 is under `min_weak_score`).
        `[0.02, 0.001]` -> `[False, False]` (a query that nothing answers).
    """

    def keeps(
        self,
        *,
        scores: list[RerankScore],
        min_score: RerankScore,
        min_weak_score: RerankScore,
        min_weak_ratio: float,
    ) -> list[bool]:
        """Return one flag per score, in the same order: True if the document stays.

        Example:
            `keeps(scores=[0.08, 0.02], min_score=0.1, min_weak_score=0.03,
            min_weak_ratio=0.25)` -> `[True, False]`.
        """
        best_score = max(scores, default=0.0)
        weak_cut = max(min_weak_score, min_weak_ratio * best_score)
        return [score >= min_score or score >= weak_cut for score in scores]
