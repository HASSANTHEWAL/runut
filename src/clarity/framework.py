"""Check framework: statuses, violations, guideline units and the runner.

Each guideline is one unit with two pure functions (PRD section 4):
- applies(model) -> bool: is this guideline relevant for this model?
- check(model, config) -> Outcome: status + violations.
The runner turns "does not apply" into not_applicable, so checks never
have to handle that case themselves.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Callable

from clarity.model import Model

TOTAL_GUIDELINES = 50  # Corradini et al. (2018)

Config = dict[str, Any]


class Status(StrEnum):
    RESPECTED = "respected"
    VIOLATED = "violated"
    NEEDS_REVIEW = "needs_review"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True)
class Violation:
    element_id: str
    message: str
    measured: Any = None    # what we found, e.g. 34 nodes
    threshold: Any = None   # the limit, e.g. 31
    suggestion: str = ""
    # The same message and suggestion in Bahasa Indonesia (the web app's first language).
    pesan: str = ""
    saran: str = ""


@dataclass(frozen=True)
class Outcome:
    """What a check function returns."""

    status: Status
    violations: tuple[Violation, ...] = ()

    @staticmethod
    def from_violations(violations: list[Violation], *, status_if_any: Status = Status.VIOLATED) -> "Outcome":
        if violations:
            return Outcome(status_if_any, tuple(violations))
        return Outcome(Status.RESPECTED)


@dataclass(frozen=True)
class Guideline:
    gid: int
    name: str
    category: str  # General, Notation, Labelling, Patterns, Appearance
    applies: Callable[[Model], bool]
    check: Callable[[Model, Config], Outcome]
    partial: bool = False  # True when only the code part of a HYB guideline is implemented
    nama: str = ""         # the guideline's name in Bahasa Indonesia


@dataclass(frozen=True)
class CheckResult:
    gid: int
    name: str
    category: str
    status: Status
    violations: tuple[Violation, ...]
    partial: bool = False
    nama: str = ""


def config_for(config: Config, gid: int) -> Config:
    """Each guideline reads its own section, e.g. [id02]."""
    return config.get(f"id{gid:02d}", {})


def run_guideline(guideline: Guideline, model: Model, config: Config) -> CheckResult:
    if not guideline.applies(model):
        outcome = Outcome(Status.NOT_APPLICABLE)
    else:
        outcome = guideline.check(model, config_for(config, guideline.gid))
    # Sort so the same input always gives exactly the same output.
    violations = tuple(sorted(outcome.violations, key=lambda v: (v.element_id, v.message)))
    return CheckResult(
        gid=guideline.gid, name=guideline.name, category=guideline.category,
        status=outcome.status, violations=violations, partial=guideline.partial, nama=guideline.nama,
    )
