"""Our code (never the AI) turns a checked RunutDraft into BPMN 2.0 XML.

- One pool, one lane per actor.
- Each element's documentation holds its source sentences as text
  ("K3: Atasan memeriksa ..."), so any BPMN tool shows a real description.
- The same sentence IDs go into an extension element for our app:
  <runut:sources><runut:source ref="K3"/></runut:sources>
- Gaps are stored in the process's extension elements.
- A simple left-to-right layout (diagram shapes), so the file renders and
  Clarity's appearance checks can run.
XML is built with ElementTree, so labels are always escaped correctly.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from xml.etree import ElementTree as ET

from runut.schema import RunutDraft
from runut.sop import Sentence

BPMN_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
BPMNDI_NS = "http://www.omg.org/spec/BPMN/20100524/DI"
DC_NS = "http://www.omg.org/spec/DD/20100524/DC"
DI_NS = "http://www.omg.org/spec/DD/20100524/DI"
RUNUT_NS = "urn:quantalabs:runut:1.0"
for prefix, uri in (("bpmn", BPMN_NS), ("bpmndi", BPMNDI_NS), ("dc", DC_NS), ("di", DI_NS), ("runut", RUNUT_NS)):
    ET.register_namespace(prefix, uri)

SIZE = {"task": (100, 80), "gateway": (50, 50), "event": (36, 36)}
COLUMN = 160      # horizontal distance between layers
ROW = 120         # vertical distance between elements stacked in one lane
POOL_X, POOL_Y, HEADER = 50, 50, 30
CONTENT_X = POOL_X + 2 * HEADER + 20  # first column, after pool and lane headers


def _q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


@dataclass
class _Node:
    id: str
    kind: str      # "task" | "gateway" | "event"
    xml_tag: str   # e.g. "task", "exclusiveGateway", "startEvent"
    name: str
    sources: list[str]
    actor: str | None = None
    actor_inferred: bool = False


def _nodes(draft: RunutDraft) -> list[_Node]:
    nodes = [_Node(t.id, "task", "task", t.name, t.source_sentences, t.actor, t.actor_inferred) for t in draft.tasks]
    nodes += [_Node(g.id, "gateway", f"{g.kind}Gateway", g.question, g.source_sentences) for g in draft.gateways]
    nodes += [_Node(e.id, "event", f"{e.kind}Event", e.name, e.source_sentences) for e in draft.events]
    return nodes


def _lanes(nodes: list[_Node], draft: RunutDraft, succ: dict, pred: dict) -> dict[str, str | None]:
    """Tasks sit in their actor's lane. Others take the lane of the nearest task:
    a start event or a join looks ahead, an end event or a split looks back."""
    actor = {n.id: n.actor for n in nodes if n.kind == "task"}

    def nearest(start: str, step: dict) -> str | None:
        queue, seen = deque(step.get(start, [])), {start}
        while queue:
            node = queue.popleft()
            if node in seen:
                continue
            seen.add(node)
            if node in actor:
                return actor[node]
            queue.extend(step.get(node, []))
        return None

    lane = {}
    for n in nodes:
        if n.kind == "task":
            lane[n.id] = n.actor
            continue
        ahead_first = n.xml_tag == "startEvent" or (n.kind == "gateway" and len(pred.get(n.id, [])) > 1)
        order = (succ, pred) if ahead_first else (pred, succ)
        lane[n.id] = nearest(n.id, order[0]) or nearest(n.id, order[1]) or (draft.actors[0] if draft.actors else None)
    return lane


def _layers(nodes: list[_Node], succ: dict) -> tuple[dict[str, int], set[tuple[str, str]]]:
    """Longest-path layering. Edges that close a loop (back edges) are ignored."""
    order = [n.id for n in nodes if n.xml_tag == "startEvent"] + [n.id for n in nodes]
    back: set[tuple[str, str]] = set()
    state: dict[str, int] = {}  # 1 = on the current path, 2 = done
    for root in order:
        if root in state:
            continue
        stack = [(root, iter(succ.get(root, [])))]
        state[root] = 1
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                state[node] = 2
                stack.pop()
            elif state.get(child) == 1:
                back.add((node, child))
            elif child not in state:
                state[child] = 1
                stack.append((child, iter(succ.get(child, []))))

    layer = {n.id: 0 for n in nodes}
    indegree = {n.id: 0 for n in nodes}
    for src, targets in succ.items():
        for t in targets:
            if (src, t) not in back:
                indegree[t] += 1
    queue = deque(n.id for n in nodes if indegree[n.id] == 0)
    while queue:
        node = queue.popleft()
        for t in succ.get(node, []):
            if (node, t) in back:
                continue
            layer[t] = max(layer[t], layer[node] + 1)
            indegree[t] -= 1
            if indegree[t] == 0:
                queue.append(t)
    return layer, back


def to_bpmn(draft: RunutDraft, sentences: list[Sentence], *, process_name: str = "Proses") -> str:
    text_of = {s.id: s.text for s in sentences}
    nodes = _nodes(draft)
    taken = {n.id for n in nodes}

    def fresh(base: str) -> str:
        new, i = base, 1
        while new in taken:
            i += 1
            new = f"{base}_{i}"
        taken.add(new)
        return new

    collab_id, pool_id, process_id = fresh("Collaboration_Runut"), fresh("Pool_Runut"), fresh("Process_Runut")
    flow_ids = [fresh(f"Flow_{i}") for i in range(1, len(draft.flows) + 1)]
    succ: dict[str, list[str]] = {}
    pred: dict[str, list[str]] = {}
    for f in draft.flows:
        succ.setdefault(f.source, []).append(f.target)
        pred.setdefault(f.target, []).append(f.source)

    lane_of = _lanes(nodes, draft, succ, pred)
    actors = list(draft.actors) or [None]
    lane_ids = {a: fresh(f"Lane_{i}") for i, a in enumerate(actors, 1)}

    # ---- semantic part ----------------------------------------------------
    root = ET.Element(_q(BPMN_NS, "definitions"), {
        "id": fresh("Definitions_Runut"), "targetNamespace": "urn:quantalabs:runut:model",
        "exporter": "Runut", "exporterVersion": "0.1",
    })
    collab = ET.SubElement(root, _q(BPMN_NS, "collaboration"), {"id": collab_id})
    ET.SubElement(collab, _q(BPMN_NS, "participant"), {"id": pool_id, "name": process_name, "processRef": process_id})
    process = ET.SubElement(root, _q(BPMN_NS, "process"), {"id": process_id, "name": process_name, "isExecutable": "false"})

    if draft.gaps:
        ext = ET.SubElement(process, _q(BPMN_NS, "extensionElements"))
        gaps = ET.SubElement(ext, _q(RUNUT_NS, "gaps"))
        for g in draft.gaps:
            attrs = {"sources": " ".join(g.source_sentences), "origin": g.origin}
            if g.rule:
                attrs["rule"] = g.rule
            ET.SubElement(gaps, _q(RUNUT_NS, "gap"), attrs).text = g.description

    if draft.actors:
        lane_set = ET.SubElement(process, _q(BPMN_NS, "laneSet"), {"id": fresh("LaneSet_Runut")})
        for a in actors:
            lane = ET.SubElement(lane_set, _q(BPMN_NS, "lane"), {"id": lane_ids[a], "name": a})
            for n in nodes:
                if lane_of[n.id] == a:
                    ET.SubElement(lane, _q(BPMN_NS, "flowNodeRef")).text = n.id

    defaults = {f.source: flow_ids[i] for i, f in enumerate(draft.flows) if f.is_default}
    for n in nodes:
        attrs = {"id": n.id}
        if n.name:
            attrs["name"] = n.name
        if n.id in defaults and n.kind == "gateway":
            attrs["default"] = defaults[n.id]
        el = ET.SubElement(process, _q(BPMN_NS, n.xml_tag), attrs)
        ET.SubElement(el, _q(BPMN_NS, "documentation")).text = "\n".join(
            f"{sid}: {text_of[sid]}" for sid in n.sources)
        ext = ET.SubElement(el, _q(BPMN_NS, "extensionElements"))
        refs = ET.SubElement(ext, _q(RUNUT_NS, "sources"))
        for sid in n.sources:
            ET.SubElement(refs, _q(RUNUT_NS, "source"), {"ref": sid})
        if n.actor_inferred:
            # The SOP does not say who does this step: "disimpulkan, perlu konfirmasi".
            ET.SubElement(ext, _q(RUNUT_NS, "actor"), {"name": n.actor or "", "inferred": "true"})

    for fid, f in zip(flow_ids, draft.flows):
        attrs = {"id": fid, "sourceRef": f.source, "targetRef": f.target}
        if f.label:
            attrs["name"] = f.label
        ET.SubElement(process, _q(BPMN_NS, "sequenceFlow"), attrs)

    # ---- layout -----------------------------------------------------------
    layer, back = _layers(nodes, succ)
    slot: dict[str, int] = {}
    per_cell: dict[tuple, int] = {}
    # The main path takes the top row: the branch with more steps after it.
    # (Not the default flag: some answers mark the happy path as default,
    # others the exception.) A loop-back or early end has few steps after it.
    def steps_after(start: str) -> int:
        seen, queue = set(), deque([start])
        while queue:
            node = queue.popleft()
            for t in succ.get(node, []):
                if (node, t) not in back and t not in seen:
                    seen.add(t)
                    queue.append(t)
        return len(seen)

    reach = {n.id: steps_after(n.id) for n in nodes}
    for n in sorted(nodes, key=lambda n: -reach[n.id]):
        cell = (lane_of[n.id], layer[n.id])
        slot[n.id] = per_cell.get(cell, 0)
        per_cell[cell] = slot[n.id] + 1
    rows = {a: max([c for (lane, _), c in per_cell.items() if lane == a] or [1]) for a in actors}
    lane_top, y = {}, POOL_Y
    for a in actors:
        lane_top[a] = y
        y += 40 + rows[a] * ROW
    pool_height = y - POOL_Y
    pool_width = (CONTENT_X - POOL_X) + (max(layer.values(), default=0) + 1) * COLUMN

    box = {}
    for n in nodes:
        w, h = SIZE[n.kind]
        cx = CONTENT_X + layer[n.id] * COLUMN + 50
        cy = lane_top[lane_of[n.id]] + 20 + ROW // 2 + slot[n.id] * ROW
        box[n.id] = (cx - w / 2, cy - h / 2, w, h)

    diagram = ET.SubElement(root, _q(BPMNDI_NS, "BPMNDiagram"), {"id": fresh("Diagram_Runut")})
    plane = ET.SubElement(diagram, _q(BPMNDI_NS, "BPMNPlane"), {"id": fresh("Plane_Runut"), "bpmnElement": collab_id})

    def shape(element_id: str, x: float, y: float, w: float, h: float, **extra: str) -> None:
        s = ET.SubElement(plane, _q(BPMNDI_NS, "BPMNShape"), {"id": f"{element_id}_di", "bpmnElement": element_id, **extra})
        ET.SubElement(s, _q(DC_NS, "Bounds"), {"x": f"{x:g}", "y": f"{y:g}", "width": f"{w:g}", "height": f"{h:g}"})

    shape(pool_id, POOL_X, POOL_Y, pool_width, pool_height, isHorizontal="true")
    if draft.actors:
        for a in actors:
            shape(lane_ids[a], POOL_X + HEADER, lane_top[a], pool_width - HEADER, 40 + rows[a] * ROW, isHorizontal="true")
    for n in nodes:
        extra = {"isMarkerVisible": "true"} if n.xml_tag == "exclusiveGateway" else {}
        shape(n.id, *box[n.id], **extra)

    for fid, f in zip(flow_ids, draft.flows):
        sx, sy, sw, sh = box[f.source]
        tx, ty, tw, th = box[f.target]
        if (f.source, f.target) in back:
            # A loop leaves from the side, drops down in the gap between columns
            # (so it never cuts through a box stacked below), runs back along the
            # bottom of its lane, and enters the target from below.
            lane_bottom = lane_top[lane_of[f.source]] + 40 + rows[lane_of[f.source]] * ROW
            low = max(lane_bottom - 12, ty + th + 25)
            gap_x = CONTENT_X + layer[f.source] * COLUMN + 50 + COLUMN / 2
            points = [(sx + sw, sy + sh / 2), (gap_x, sy + sh / 2), (gap_x, low),
                      (tx + tw / 2, low), (tx + tw / 2, ty + th)]
        else:
            start, end = (sx + sw, sy + sh / 2), (tx, ty + th / 2)
            if start[1] == end[1]:
                points = [start, end]
            else:
                mid = (start[0] + end[0]) / 2
                points = [start, (mid, start[1]), (mid, end[1]), end]
        edge = ET.SubElement(plane, _q(BPMNDI_NS, "BPMNEdge"), {"id": f"{fid}_di", "bpmnElement": fid})
        for px, py in points:
            ET.SubElement(edge, _q(DI_NS, "waypoint"), {"x": f"{px:g}", "y": f"{py:g}"})

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"
