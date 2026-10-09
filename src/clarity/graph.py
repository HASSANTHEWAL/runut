"""Graph helpers: post-dominators and reachability.

B post-dominates A when every path from A to the exit passes through B.
The nearest such B is A's immediate post-dominator. ID 19 uses this to
find the join that closes a split.
"""

from __future__ import annotations

from collections import deque

from clarity.model import Model

EXIT = "__exit__"
Graph = dict[str, list[str]]  # node -> successors, in a fixed order


def scope_graph(model: Model, scope_id: str) -> Graph:
    """Flow graph of one process or sub-process, with a virtual EXIT node.

    Nodes without successors (end events, dead ends) are linked to EXIT so
    there is exactly one end. An activity with a boundary event gets an extra
    edge to that event, because the exception path also leaves the activity.
    """
    nodes = [e.id for e in model.children_of(scope_id)]
    inside = set(nodes)
    succ: Graph = {n: [] for n in nodes}
    for f in model.flows:
        if f.source in inside and f.target in inside:
            succ[f.source].append(f.target)
    for e in model.children_of(scope_id):
        if e.attached_to in inside:
            succ[e.attached_to].append(e.id)
    for n in nodes:
        if not succ[n]:
            succ[n].append(EXIT)
    succ[EXIT] = []
    return succ


def post_dominators(succ: Graph, exit_node: str = EXIT) -> dict[str, frozenset[str]]:
    """pdom(n) = {n} + the nodes that post-dominate *every* successor of n.

    Start with "everything post-dominates everything" and shrink the sets
    until nothing changes. Nodes that can never reach the exit are dropped.
    """
    live = {n for n in succ if reaches(succ, n, exit_node)} | {exit_node}
    pdom = {n: frozenset(live) for n in live}
    pdom[exit_node] = frozenset({exit_node})
    changed = True
    while changed:
        changed = False
        for n in sorted(live - {exit_node}):
            nexts = [pdom[s] for s in succ[n] if s in live]
            new = frozenset({n}) | frozenset.intersection(*nexts)
            if new != pdom[n]:
                pdom[n] = new
                changed = True
    return pdom


def immediate_post_dominators(pdom: dict[str, frozenset[str]]) -> dict[str, str]:
    """The nearest strict post-dominator: the one with exactly one node fewer in its set."""
    ipdom = {}
    for n, doms in pdom.items():
        for d in doms - {n}:
            if len(pdom[d]) == len(doms) - 1:
                ipdom[n] = d
                break
    return ipdom


def reaches(succ: Graph, start: str, goal: str) -> bool:
    """Is there a path from start to goal (at least one step if start == goal)?"""
    seen: set[str] = set()
    queue = deque(succ.get(start, []))
    while queue:
        n = queue.popleft()
        if n == goal:
            return True
        if n not in seen:
            seen.add(n)
            queue.extend(succ.get(n, []))
    return False
