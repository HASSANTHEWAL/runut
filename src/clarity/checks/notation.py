"""Notation guidelines (PRD table 5): ID 16, 17, 18, 20, 21, 22 (ID 19 comes later)."""

from __future__ import annotations

from clarity.framework import Config, Guideline, Outcome, Violation
from clarity.model import Model

CATEGORY = "Notation"


def _has_gateways(model: Model) -> bool:
    return bool(model.gateways)


def _counts(model: Model, element_id: str) -> tuple[int, int]:
    return len(model.incoming(element_id)), len(model.outgoing(element_id))


# ---- ID 16: Use explicit gateways ----------------------------------------

def _id16_applies(model: Model) -> bool:
    return any(e.is_activity or e.is_event for e in model.elements)


def _id16_check(model: Model, config: Config) -> Outcome:
    violations = []
    for e in model.elements:
        if not (e.is_activity or e.is_event):
            continue
        n_in, n_out = _counts(model, e.id)
        if n_in > 1 or n_out > 1:
            violations.append(Violation(
                element_id=e.id,
                message=f"'{e.name or e.id}' splits or merges the flow by itself.",
                measured=f"in={n_in}, out={n_out}", threshold="in<=1, out<=1",
                suggestion="Put an explicit gateway before (merge) or after (split) this element.",
            ))
    return Outcome.from_violations(violations)


# ---- ID 17: Mark exclusive gateways --------------------------------------

def _xor_with_shape(model: Model) -> list:
    return [g for g in model.gateways
            if g.type == "exclusiveGateway" and g.id in model.shape_by_id]


def _id17_applies(model: Model) -> bool:
    # Without diagram shapes we cannot see the marker, so we do not judge.
    return model.has_di and bool(_xor_with_shape(model))


def _id17_check(model: Model, config: Config) -> Outcome:
    violations = [
        Violation(
            element_id=g.id,
            message=f"Exclusive gateway '{g.name or g.id}' is drawn without its X marker.",
            measured=f"isMarkerVisible={model.shape_by_id[g.id].is_marker_visible}",
            threshold="isMarkerVisible=true",
            suggestion="Show the X marker so readers can tell XOR from other gateways.",
        )
        for g in _xor_with_shape(model)
        if model.shape_by_id[g.id].is_marker_visible is not True
    ]
    return Outcome.from_violations(violations)


# ---- ID 18: Split and join flows consistently ----------------------------

def _id18_check(model: Model, config: Config) -> Outcome:
    violations = []
    for g in model.gateways:
        n_in, n_out = _counts(model, g.id)
        # Paper's formula: 0 if pure split or pure join, otherwise 1.
        if (n_in == 1 and n_out > 1) or (n_in > 1 and n_out == 1):
            continue
        violations.append(Violation(
            element_id=g.id,
            message=f"Gateway '{g.name or g.id}' is neither a pure split nor a pure join.",
            measured=f"in={n_in}, out={n_out}", threshold="in=1,out>1 or in>1,out=1",
            suggestion="Use two gateways: one to merge the incoming flows, one to split.",
        ))
    return Outcome.from_violations(violations)


# ---- ID 20: Use meaningful gateways --------------------------------------

def _id20_check(model: Model, config: Config) -> Outcome:
    violations = []
    for g in model.gateways:
        n_in, n_out = _counts(model, g.id)
        if n_in == 1 and n_out == 1:
            violations.append(Violation(
                element_id=g.id,
                message=f"Gateway '{g.name or g.id}' has one way in and one way out, so it decides nothing.",
                measured=f"in={n_in}, out={n_out}", threshold="more than one in or out",
                suggestion="Remove this gateway and connect the flows directly.",
            ))
    return Outcome.from_violations(violations)


# ---- ID 21: Minimize inclusive OR gateways -------------------------------

def _id21_check(model: Model, config: Config) -> Outcome:
    violations = [
        Violation(
            element_id=g.id,
            message=f"Inclusive (OR) gateway '{g.name or g.id}' is hard to understand.",
            measured="inclusiveGateway", threshold="no inclusive gateways",
            suggestion="Where possible, rewrite with exclusive (XOR) and parallel (AND) gateways.",
        )
        for g in model.gateways if g.type == "inclusiveGateway"
    ]
    return Outcome.from_violations(violations)


# ---- ID 22: Use default flows --------------------------------------------

def _decision_splits(model: Model) -> list:
    return [g for g in model.gateways
            if g.type in ("exclusiveGateway", "inclusiveGateway") and model.is_split(g.id)]


def _id22_applies(model: Model) -> bool:
    return bool(_decision_splits(model))


def _id22_check(model: Model, config: Config) -> Outcome:
    violations = []
    for g in _decision_splits(model):
        if not any(f.is_default for f in model.outgoing(g.id)):
            violations.append(Violation(
                element_id=g.id,
                message=f"Split '{g.name or g.id}' has no default flow.",
                measured="no default flow", threshold="1 default flow",
                suggestion="Mark the 'otherwise' branch as the default flow.",
            ))
    return Outcome.from_violations(violations)


GUIDELINES = [
    Guideline(16, "Use explicit gateways", CATEGORY, _id16_applies, _id16_check),
    Guideline(17, "Mark exclusive gateways", CATEGORY, _id17_applies, _id17_check),
    Guideline(18, "Split and join flows consistently", CATEGORY, _has_gateways, _id18_check),
    Guideline(20, "Use meaningful gateways", CATEGORY, _has_gateways, _id20_check),
    Guideline(21, "Minimize inclusive OR gateways", CATEGORY, _has_gateways, _id21_check),
    Guideline(22, "Use default flows", CATEGORY, _id22_applies, _id22_check),
]
