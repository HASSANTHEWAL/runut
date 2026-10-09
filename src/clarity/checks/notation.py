"""Notation guidelines (PRD table 5): ID 16, 17, 18, 19, 20, 21, 22."""

from __future__ import annotations

from collections import deque

from clarity import graph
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


# ---- ID 19: Balance gateways ---------------------------------------------

BALANCED_TYPES = ("exclusiveGateway", "inclusiveGateway", "parallelGateway")
SHORT = {"exclusiveGateway": "XOR", "inclusiveGateway": "OR", "parallelGateway": "AND",
         "complexGateway": "complex", "eventBasedGateway": "event-based"}
TRADE_OFF_ID14 = (
    " If the branches end in separate end events on purpose (one end event per"
    " outcome, which ID 14 prefers), this is a deliberate trade-off a reviewer can accept."
)


def _balanced_splits(model: Model) -> list:
    # Event-based and complex gateways are excluded (PRD table 5).
    return [g for g in model.gateways
            if g.type in BALANCED_TYPES and len(model.outgoing(g.id)) > 1]


def _is_join_gateway(model: Model, element_id: str) -> bool:
    e = model.element_by_id.get(element_id)
    return e is not None and e.is_gateway and len(model.incoming(element_id)) > 1


def _closing_join(model: Model, split_id: str, ipdom: dict[str, str]) -> str | None:
    """Walk up the post-dominator chain to the first join gateway."""
    node = ipdom.get(split_id)
    while node is not None and node != graph.EXIT:
        if _is_join_gateway(model, node):
            return node
        node = ipdom.get(node)
    return None


def _loop_join(model: Model, split_id: str, succ: graph.Graph) -> str | None:
    """A loop: a branch of the split leads back to a join gateway before it."""
    if _is_join_gateway(model, split_id) and graph.reaches(succ, split_id, split_id):
        # A mixed gateway (in>1, out>1) that is its own loop entry. ID 18 reports
        # the mixing; here it simply closes its own loop.
        return split_id
    seen: set[str] = set()
    queue = deque(succ.get(split_id, []))
    while queue:
        node = queue.popleft()
        if node in seen or node == split_id:
            continue
        seen.add(node)
        if _is_join_gateway(model, node) and graph.reaches(succ, node, split_id):
            return node
        queue.extend(succ.get(node, []))
    return None


def _id19_applies(model: Model) -> bool:
    return bool(_balanced_splits(model))


def _id19_check(model: Model, config: Config) -> Outcome:
    violations = []
    splits = _balanced_splits(model)
    for scope in model.scopes():
        in_scope = [s for s in splits if s.parent_id == scope]
        if not in_scope:
            continue
        succ = graph.scope_graph(model, scope)
        ipdom = graph.immediate_post_dominators(graph.post_dominators(succ))
        for split in in_scope:
            join_id = _closing_join(model, split.id, ipdom) or _loop_join(model, split.id, succ)
            label = split.name or split.id
            if join_id is None:
                violations.append(Violation(
                    element_id=split.id,
                    message=f"Split '{label}' has no matching join: its branches never come back together.",
                    measured="no join", threshold=f"a closing {SHORT[split.type]} join",
                    suggestion=f"Merge the branches with an {SHORT[split.type]} join before continuing." + TRADE_OFF_ID14,
                ))
                continue
            join = model.element_by_id[join_id]
            if join.type != split.type:
                violations.append(Violation(
                    element_id=split.id,
                    message=f"{SHORT[split.type]} split '{label}' is closed by {SHORT[join.type]} join '{join.name or join_id}'.",
                    measured=f"split={SHORT[split.type]}, join={SHORT[join.type]}", threshold="same gateway type",
                    suggestion=f"Close the split with an {SHORT[split.type]} join so the reader sees the same logic open and close.",
                ))
            elif split.type == "parallelGateway":
                n_out, n_in = len(model.outgoing(split.id)), len(model.incoming(join_id))
                if n_in != n_out:
                    violations.append(Violation(
                        element_id=split.id,
                        message=f"AND split '{label}' opens {n_out} branches, but AND join '{join.name or join_id}' waits for {n_in}.",
                        measured=f"join in={n_in}, split out={n_out}", threshold="join in = split out",
                        suggestion="Give each AND split its own AND join with the same number of branches.",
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
    Guideline(19, "Balance gateways", CATEGORY, _id19_applies, _id19_check),
    Guideline(20, "Use meaningful gateways", CATEGORY, _has_gateways, _id20_check),
    Guideline(21, "Minimize inclusive OR gateways", CATEGORY, _has_gateways, _id21_check),
    Guideline(22, "Use default flows", CATEGORY, _id22_applies, _id22_check),
]
