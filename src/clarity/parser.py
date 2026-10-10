"""Safe BPMN 2.0 XML parser: the only module that reads XML.

defusedxml blocks the classic XML attacks:
- XXE (external entities that read local files or call URLs)
- "billion laughs" (entities that expand into gigabytes of text)
BPMN never needs a DTD, so we forbid DTDs completely.
"""

from __future__ import annotations

import re
from pathlib import Path
from xml.etree.ElementTree import Element as XmlElement
from xml.etree.ElementTree import ParseError

import defusedxml.ElementTree as SafeET
from defusedxml import DefusedXmlException

from clarity.model import (
    ACTIVITY_TYPES, EVENT_TYPES, GATEWAY_TYPES, SCOPE_TYPES,
    Bounds, Element, Flow, Lane, MessageFlow, Model, Pool, Process, Shape,
)

BPMN_MODEL_NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"
FLOW_NODE_TYPES = ACTIVITY_TYPES | GATEWAY_TYPES | EVENT_TYPES


class BPMNParseError(Exception):
    """The file is not safe or not a BPMN 2.0 model."""


def _local(tag: str) -> str:
    """'{http://...}userTask' -> 'userTask'. Works for any namespace prefix."""
    return tag.rsplit("}", 1)[-1]


def _clean(text: str | None) -> str | None:
    """Collapse whitespace (labels often contain line breaks); empty -> None."""
    if text is None:
        return None
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def _documentation(node: XmlElement) -> str | None:
    parts = [_clean("".join(d.itertext())) for d in node if _local(d.tag) == "documentation"]
    return _clean(" ".join(p for p in parts if p))


# bpmn.io writes fill colours in one of two attributes, depending on version.
FILL_ATTRS = (
    "{http://bpmn.io/schema/bpmn/biocolor/1.0}fill",
    "{http://www.omg.org/spec/BPMN/non-normative/color/1.0}background-color",
)


def _fill(node: XmlElement) -> str | None:
    value = next((node.get(a) for a in FILL_ATTRS if node.get(a)), None)
    return value.strip().lower() if value else None


def _bool_attr(value: str | None) -> bool | None:
    if value is None:
        return None
    return value.strip().lower() == "true"


def parse_bpmn(source: str | Path | bytes) -> Model:
    """Parse a BPMN file path, or raw XML bytes, into a Model."""
    try:
        if isinstance(source, bytes):
            root = SafeET.fromstring(source, forbid_dtd=True)
        else:
            root = SafeET.parse(str(source), forbid_dtd=True).getroot()
    except DefusedXmlException as exc:
        raise BPMNParseError(f"Unsafe XML rejected: {type(exc).__name__}") from exc
    except ParseError as exc:
        raise BPMNParseError(f"Not well-formed XML: {exc}") from exc

    if root.tag != f"{{{BPMN_MODEL_NS}}}definitions":
        raise BPMNParseError("Not a BPMN 2.0 file (root must be bpmn:definitions)")

    return _build_model(root)


def _build_model(root: XmlElement) -> Model:
    elements: list[Element] = []
    flows_raw: list[tuple[str, str, str, str | None]] = []
    processes: list[Process] = []
    lanes: list[Lane] = []
    pools: list[Pool] = []
    shapes: list[Shape] = []
    message_flows: list[MessageFlow] = []
    text_annotations: list[str] = []

    # Pools: participants inside a collaboration point to a process.
    # Message flows and text annotations can sit anywhere, so scan everything.
    pool_by_process: dict[str, str] = {}
    for node in root.iter():
        kind = _local(node.tag)
        if kind == "participant":
            pid = node.get("processRef")
            pools.append(Pool(id=node.get("id", ""), name=_clean(node.get("name")), process_id=pid))
            if pid:
                pool_by_process[pid] = node.get("id", "")
        elif kind == "messageFlow":
            message_flows.append(MessageFlow(
                id=node.get("id", ""), source=node.get("sourceRef", ""),
                target=node.get("targetRef", ""), name=_clean(node.get("name")),
            ))
        elif kind == "textAnnotation":
            text_annotations.append(node.get("id", ""))

    for proc in root:
        if _local(proc.tag) != "process":
            continue
        proc_id = proc.get("id", "")
        processes.append(Process(id=proc_id, name=_clean(proc.get("name"))))

        # Lanes can be nested (childLaneSet); the deepest lane wins.
        lane_of: dict[str, str] = {}

        def walk_lanes(container: XmlElement, parent_lane: str | None = None) -> None:
            for lane_set in container:
                if _local(lane_set.tag) not in ("laneSet", "childLaneSet"):
                    continue
                for lane in lane_set:
                    if _local(lane.tag) != "lane":
                        continue
                    lane_id = lane.get("id", "")
                    lanes.append(Lane(
                        id=lane_id, name=_clean(lane.get("name")),
                        process_id=proc_id, parent_id=parent_lane,
                    ))
                    for ref in lane:
                        if _local(ref.tag) == "flowNodeRef" and ref.text:
                            lane_of[ref.text.strip()] = lane_id
                    walk_lanes(lane, lane_id)

        walk_lanes(proc)

        def walk(container: XmlElement, parent_id: str, inherited_lane: str | None) -> None:
            for node in container:
                kind = _local(node.tag)
                if kind == "sequenceFlow":
                    flows_raw.append((
                        node.get("id", ""), node.get("sourceRef", ""),
                        node.get("targetRef", ""), _clean(node.get("name")),
                    ))
                    continue
                if kind not in FLOW_NODE_TYPES:
                    continue
                node_id = node.get("id", "")
                lane_id = lane_of.get(node_id, inherited_lane)
                elements.append(Element(
                    id=node_id,
                    type=kind,
                    name=_clean(node.get("name")),
                    documentation=_documentation(node),
                    process_id=proc_id,
                    parent_id=parent_id,
                    lane_id=lane_id,
                    pool_id=pool_by_process.get(proc_id),
                    default_flow=node.get("default"),
                    attached_to=node.get("attachedToRef"),
                    event_definitions=tuple(
                        _local(c.tag) for c in node if _local(c.tag).endswith("EventDefinition")
                    ),
                    triggered_by_event=bool(_bool_attr(node.get("triggeredByEvent"))),
                ))
                if kind in SCOPE_TYPES:
                    walk(node, node_id, lane_id)

        walk(proc, proc_id, None)

    # A flow is "default" when its source element names it in its default attribute.
    defaults = {e.default_flow for e in elements if e.default_flow}
    flows = [
        Flow(id=fid, source=src, target=tgt, name=name, is_default=fid in defaults)
        for fid, src, tgt, name in flows_raw
    ]

    # Diagram interchange (DI): shapes with bounds and the XOR marker flag.
    has_di = False
    for node in root.iter():
        if _local(node.tag) != "BPMNShape":
            continue
        has_di = True
        bounds_node = next((c for c in node if _local(c.tag) == "Bounds"), None)
        if bounds_node is None:
            continue
        shapes.append(Shape(
            element_id=node.get("bpmnElement", ""),
            bounds=Bounds(
                x=float(bounds_node.get("x", 0)), y=float(bounds_node.get("y", 0)),
                width=float(bounds_node.get("width", 0)), height=float(bounds_node.get("height", 0)),
            ),
            is_marker_visible=_bool_attr(node.get("isMarkerVisible")),
            is_expanded=_bool_attr(node.get("isExpanded")),
            fill=_fill(node),
        ))

    return Model(
        elements=tuple(elements), flows=tuple(flows), shapes=tuple(shapes),
        processes=tuple(processes), lanes=tuple(lanes), pools=tuple(pools),
        message_flows=tuple(message_flows), text_annotations=tuple(text_annotations),
        has_di=has_di,
    )
