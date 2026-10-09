"""Runs all registered guidelines on a model and builds the report."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from clarity.checks import ALL_GUIDELINES
from clarity.framework import CheckResult, Config, Guideline, run_guideline
from clarity.model import Model
from clarity.score import Score, compute_score

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "default.toml"


def load_config(path: str | Path | None = None) -> Config:
    with open(path or DEFAULT_CONFIG_PATH, "rb") as fh:
        return tomllib.load(fh)


@dataclass(frozen=True)
class Report:
    results: tuple[CheckResult, ...]
    score: Score


def run_checks(model: Model, config: Config, guidelines: list[Guideline] | None = None) -> Report:
    guidelines = sorted(guidelines if guidelines is not None else ALL_GUIDELINES, key=lambda g: g.gid)
    results = tuple(run_guideline(g, model, config) for g in guidelines)
    return Report(results=results, score=compute_score(list(results)))
