"""Internal graph model of a BPMN file.

Every check reads this model, never the raw XML. All classes are frozen
dataclasses, so a check cannot change the model by accident.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

ACTIVITY_TYPES = frozenset({
    "task", "userTask", "manualTask", "serviceTask", "scriptTask",
    "sendTask", "receiveTask", "businessRuleTask",
    "subProcess", "callActivity", "transaction", "adHocSubProcess",
})
GATEWAY_TYPES = frozenset({
    "exclusiveGateway", "inclusiveGateway", "parallelGateway",
    "eventBasedGateway", "complexGateway",
})
EVENT_TYPES = frozenset({
    "startEvent", "endEvent", "intermediateCatchEvent",
    "intermediateThrowEvent", "boundaryEvent",
})
# Containers whose children form their own scope (own start/end events).
SCOPE_TYPES = frozenset({"subProcess", "transaction", "adHocSubProcess"})


@dataclass(frozen=True)
class Element:
    """One flow node: an activity, gateway or event."""

    id: str
    type: str                    # BPMN tag name, e.g. "userTask", "exclusiveGateway"
    name: str | None = None      # label, whitespace collapsed; None if empty
    documentation: str | None = None
    process_id: str | None = None  # top-level process that owns this element
    parent_id: str | None = None   # direct container: a process or a sub-process
    lane_id: str | None = None
    pool_id: str | None = None     # participant (pool) id, if in a collaboration
    default_flow: str | None = None  # gateways/activities: id of the default flow
    attached_to: str | None = None   # boundary events: the activity they sit on
    event_definitions: tuple[str, ...] = ()  # e.g. ("terminateEventDefinition",)
    triggered_by_event: bool = False  # True for event sub-processes

    @property
    def is_activity(self) -> bool:
        return self.type in ACTIVITY_TYPES

    @property
    def is_gateway(self) -> bool:
        return self.type in GATEWAY_TYPES

    @property
    def is_event(self) -> bool:
        return self.type in EVENT_TYPES


@dataclass(frozen=True)
class Flow:
    """One sequence flow (an arrow between two flow nodes)."""

    id: str
    source: str
    target: str
    name: str | None = None
    is_default: bool = False


@dataclass(frozen=True)
class MessageFlow:
    """One message flow (a dashed arrow between two pools).

    Each end is a flow node id, or a participant id when it touches a pool's
    border (always the case for a black-box pool).
    """

    id: str
    source: str
    target: str
    name: str | None = None


@dataclass(frozen=True)
class Bounds:
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class Shape:
    """Diagram (DI) information for one element."""

    element_id: str
    bounds: Bounds
    is_marker_visible: bool | None = None  # None = attribute not present
    is_expanded: bool | None = None  # sub-processes: False = drawn collapsed
    fill: str | None = None  # fill colour, lower-cased, e.g. "#bbdefb"


@dataclass(frozen=True)
class Process:
    id: str
    name: str | None = None


@dataclass(frozen=True)
class Lane:
    id: str
    name: str | None = None
    process_id: str | None = None
    parent_id: str | None = None  # the enclosing lane, for nested lanes


@dataclass(frozen=True)
class Pool:
    id: str                      # the participant id
    name: str | None = None
    process_id: str | None = None  # None = black-box pool


@dataclass(frozen=True)
class Model:
    elements: tuple[Element, ...] = ()
    flows: tuple[Flow, ...] = ()
    shapes: tuple[Shape, ...] = ()
    processes: tuple[Process, ...] = ()
    lanes: tuple[Lane, ...] = ()
    pools: tuple[Pool, ...] = ()
    message_flows: tuple[MessageFlow, ...] = ()
    text_annotations: tuple[str, ...] = ()  # ids of text annotations
    has_di: bool = False

    # Lookup tables, built once on first use.

    @cached_property
    def element_by_id(self) -> dict[str, Element]:
        return {e.id: e for e in self.elements}

    @cached_property
    def shape_by_id(self) -> dict[str, Shape]:
        return {s.element_id: s for s in self.shapes}

    @cached_property
    def _incoming(self) -> dict[str, tuple[Flow, ...]]:
        table: dict[str, list[Flow]] = {}
        for f in self.flows:
            table.setdefault(f.target, []).append(f)
        return {k: tuple(v) for k, v in table.items()}

    @cached_property
    def _outgoing(self) -> dict[str, tuple[Flow, ...]]:
        table: dict[str, list[Flow]] = {}
        for f in self.flows:
            table.setdefault(f.source, []).append(f)
        return {k: tuple(v) for k, v in table.items()}

    def pool_of(self, node_id: str) -> str | None:
        """The pool a message flow end belongs to: a participant id, or the
        pool of a flow node. None when it is neither."""
        if any(p.id == node_id for p in self.pools):
            return node_id
        e = self.element_by_id.get(node_id)
        return e.pool_id if e else None

    def incoming(self, element_id: str) -> tuple[Flow, ...]:
        return self._incoming.get(element_id, ())

    def outgoing(self, element_id: str) -> tuple[Flow, ...]:
        return self._outgoing.get(element_id, ())

    def is_split(self, element_id: str) -> bool:
        """A split has exactly one way in and several ways out."""
        return len(self.incoming(element_id)) <= 1 and len(self.outgoing(element_id)) > 1

    def is_join(self, element_id: str) -> bool:
        """A join has several ways in and one way out."""
        return len(self.incoming(element_id)) > 1 and len(self.outgoing(element_id)) <= 1

    @property
    def activities(self) -> list[Element]:
        return [e for e in self.elements if e.is_activity]

    @property
    def gateways(self) -> list[Element]:
        return [e for e in self.elements if e.is_gateway]

    @property
    def events(self) -> list[Element]:
        return [e for e in self.elements if e.is_event]

    def children_of(self, container_id: str) -> list[Element]:
        """Elements directly inside a process or sub-process."""
        return [e for e in self.elements if e.parent_id == container_id]

    def scopes(self) -> list[str]:
        """Ids of every process and expanded sub-process (each has its own flow)."""
        ids = [p.id for p in self.processes]
        ids += [e.id for e in self.elements if e.type in SCOPE_TYPES]
        return ids
