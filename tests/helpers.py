from pathlib import Path

from clarity.checks import ALL_GUIDELINES
from clarity.engine import load_config
from clarity.framework import CheckResult, run_guideline
from clarity.parser import parse_bpmn

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "checks"
CONFIG = load_config()


def run(gid: int, fixture: str) -> CheckResult:
    """Run one guideline on fixtures/checks/<fixture>.bpmn with the default config."""
    guideline = next((g for g in ALL_GUIDELINES if g.gid == gid), None)
    assert guideline is not None, f"guideline {gid} is not registered"
    return run_guideline(guideline, parse_bpmn(FIXTURES / f"{fixture}.bpmn"), CONFIG)


def ids(result: CheckResult) -> set[str]:
    return {v.element_id for v in result.violations}
