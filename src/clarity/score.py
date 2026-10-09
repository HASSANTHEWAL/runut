"""Understandability score.

Score = (respected + 0.5 x needs_review) / applicable x 100,
where applicable = respected + violated + needs_review.
The report always says how many of the 50 guidelines were checked,
so the score never looks like it covers all 50.
"""

from __future__ import annotations

from dataclasses import dataclass

from clarity.framework import TOTAL_GUIDELINES, CheckResult, Status


@dataclass(frozen=True)
class Score:
    value: float | None   # None when no guideline applied
    checked: int          # guidelines we ran
    applicable: int       # of those, how many applied to this model
    total: int = TOTAL_GUIDELINES

    def summary(self) -> str:
        coverage = f"{self.checked} of {self.total} guidelines checked, {self.applicable} applied"
        if self.value is None:
            return f"Score n/a ({coverage})"
        return f"Score {round(self.value)} ({coverage})"


def compute_score(results: list[CheckResult]) -> Score:
    counts = {s: 0 for s in Status}
    for r in results:
        counts[r.status] += 1
    applicable = counts[Status.RESPECTED] + counts[Status.VIOLATED] + counts[Status.NEEDS_REVIEW]
    value = None
    if applicable:
        value = (counts[Status.RESPECTED] + 0.5 * counts[Status.NEEDS_REVIEW]) / applicable * 100
    return Score(value=value, checked=len(results), applicable=applicable)
