"""General guidelines (PRD table 4): ID 2, 8, 12, 13."""

from __future__ import annotations

from clarity.framework import Config, Guideline, Outcome, Violation
from clarity.model import SCOPE_TYPES, Model

CATEGORY = "General"


# ---- ID 2: Minimize model size -------------------------------------------

def _id02_applies(model: Model) -> bool:
    return bool(model.processes)


def _id02_check(model: Model, config: Config) -> Outcome:
    limit = config["max_size"]
    violations = []
    for proc in model.processes:
        size = sum(
            1 for e in model.elements
            if e.process_id == proc.id and (e.is_activity or e.is_gateway)
        )
        if size > limit:
            violations.append(Violation(
                element_id=proc.id,
                message=f"Process has {size} activities and gateways (limit {limit}).",
                measured=size, threshold=limit,
                suggestion="Split the process, or move groups of steps into sub-processes.",
                pesan=f"Proses memiliki {size} aktivitas dan gateway (batas {limit}).",
                saran="Pecah proses ini, atau kelompokkan langkah ke dalam sub-proses.",
            ))
    return Outcome.from_violations(violations)


# ---- ID 8: Provide activity descriptions ---------------------------------

def _id08_applies(model: Model) -> bool:
    return bool(model.activities)


def _id08_check(model: Model, config: Config) -> Outcome:
    violations = [
        Violation(
            element_id=a.id,
            message=f"Activity '{a.name or a.id}' has no documentation.",
            measured="empty", threshold="non-empty documentation",
            suggestion="Add a short description in the activity's documentation field.",
            pesan=f"Aktivitas '{a.name or a.id}' tidak punya deskripsi (documentation).",
            saran="Tambahkan deskripsi singkat di kolom documentation aktivitas.",
        )
        for a in model.activities if not a.documentation
    ]
    return Outcome.from_violations(violations)


# ---- ID 12: Use start and end events explicitly --------------------------

def _scopes_with_content(model: Model) -> list[str]:
    """Every process and every expanded sub-process that has elements inside."""
    return [s for s in model.scopes() if model.children_of(s)]


def _id12_applies(model: Model) -> bool:
    return bool(_scopes_with_content(model))


def _id12_check(model: Model, config: Config) -> Outcome:
    violations = []
    for scope in _scopes_with_content(model):
        children = model.children_of(scope)
        for event_type, word in (("startEvent", "start"), ("endEvent", "end")):
            count = sum(1 for e in children if e.type == event_type)
            if count == 0:
                violations.append(Violation(
                    element_id=scope,
                    message=f"'{scope}' has no {word} event.",
                    measured=0, threshold=1,
                    suggestion=f"Add an explicit {word} event so readers see where the flow {'begins' if word == 'start' else 'ends'}.",
                    pesan=f"'{scope}' tidak punya {word} event.",
                    saran=f"Tambahkan {word} event yang eksplisit agar pembaca tahu di mana alur {'dimulai' if word == 'start' else 'berakhir'}.",
                ))
    return Outcome.from_violations(violations)


# ---- ID 13: Use start events consistently --------------------------------

def _normal_scopes(model: Model) -> list[str]:
    """Scopes except event sub-processes (those start on their own trigger)."""
    event_subs = {e.id for e in model.elements if e.type in SCOPE_TYPES and e.triggered_by_event}
    return [s for s in model.scopes() if s not in event_subs]


def _id13_applies(model: Model) -> bool:
    return any(e.type == "startEvent" for e in model.elements)


def _id13_check(model: Model, config: Config) -> Outcome:
    violations = []
    for scope in _normal_scopes(model):
        starts = [e for e in model.children_of(scope) if e.type == "startEvent"]
        if len(starts) > 1:
            violations += [
                Violation(
                    element_id=s.id,
                    message=f"'{scope}' has {len(starts)} start events.",
                    measured=len(starts), threshold=1,
                    suggestion="Use one start event; for different triggers use one event-based start (event-based gateway after a single start).",
                    pesan=f"'{scope}' punya {len(starts)} start event.",
                    saran="Gunakan satu start event; untuk pemicu yang berbeda, pakai event-based gateway setelah satu start event.",
                )
                for s in starts
            ]
    return Outcome.from_violations(violations)


GUIDELINES = [
    Guideline(2, "Minimize model size", CATEGORY, _id02_applies, _id02_check, nama="Minimalkan ukuran model"),
    Guideline(8, "Provide activity descriptions", CATEGORY, _id08_applies, _id08_check, nama="Beri deskripsi aktivitas"),
    Guideline(12, "Use start and end events explicitly", CATEGORY, _id12_applies, _id12_check, nama="Gunakan start dan end event secara eksplisit"),
    Guideline(13, "Use start events consistently", CATEGORY, _id13_applies, _id13_check, nama="Gunakan start event secara konsisten"),
]
