"""How the gold labels of one slice were checked: who judged, and every disagreement.

A second model labelled each slice blind (it saw the records and the query texts, not the
labels). A third model graded each pair the two disagreed on, also blind. The final grade
of such a pair is the median of the three grades.
"""

import statistics
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict

from tests._support.benchmark_slice import BENCHMARK_ROOT, BenchmarkSlice

# 0: noise (the record is not listed in `relevant`). 1 and 2: as in `Grade`.
type JudgedGrade = Literal[0, 1, 2]


class LabelDisagreement(BaseModel):
    """One (query, record) pair that the generator and the checker graded differently."""

    model_config = ConfigDict(extra="forbid")

    query_id: str
    q: str
    record: str
    generator: JudgedGrade
    checker: JudgedGrade
    adjudicator: JudgedGrade
    final: JudgedGrade
    # The adjudicator's one-sentence reason.
    reason: str

    def median(self) -> int:
        return int(statistics.median([self.generator, self.checker, self.adjudicator]))


class LabelReview(BaseModel):
    """The label check of one slice."""

    model_config = ConfigDict(extra="forbid")

    slice: str
    generator: str
    checker: str
    # None: the generator and the checker agreed on every pair, so nobody had to decide.
    adjudicator: str | None
    # A pair is one (query, record) that the generator or the checker listed.
    pairs_compared: int
    pairs_agreed: int
    disagreements: list[LabelDisagreement]

    @classmethod
    def load(cls, *, name: str) -> Self:
        path = BENCHMARK_ROOT / "labels" / f"{name}.json"
        return cls.model_validate_json(path.read_bytes())

    def problems(self, *, benchmark_slice: BenchmarkSlice) -> list[str]:
        """Return every disagreement whose final grade is not the median or not in the slice."""
        relevant = {query.id: query.relevant for query in benchmark_slice.queries}
        problems = [
            f"{pair.query_id} {pair.record}: final {pair.final} is not the median"
            for pair in self.disagreements
            if pair.final != pair.median()
        ]
        problems += [
            f"{pair.query_id} {pair.record}: the slice does not have the final grade {pair.final}"
            for pair in self.disagreements
            if relevant[pair.query_id].get(pair.record, 0) != pair.final
        ]
        if self.pairs_compared - self.pairs_agreed != len(self.disagreements):
            problems.append("the counts do not match the list of disagreements")
        return problems
