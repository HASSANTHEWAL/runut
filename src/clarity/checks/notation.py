"""Notation guidelines (PRD table 5): ID 10, 11, 14, 15, 16, 17, 18, 19, 20, 21, 22, 24."""

from __future__ import annotations

from collections import deque

from clarity import graph
from clarity.framework import Config, Guideline, Outcome, Status, Violation
from clarity.model import SCOPE_TYPES, Model

CATEGORY = "Notation"


def _has_gateways(model: Model) -> bool:
    return bool(model.gateways)


def _counts(model: Model, element_id: str) -> tuple[int, int]:
    return len(model.incoming(element_id)), len(model.outgoing(element_id))


def _violated_or_review(violated: list[Violation], review: list[Violation]) -> Outcome:
    """Violated if anything is clearly wrong; else needs_review if a person must
    look; else respected. All findings are reported either way."""
    if violated:
        return Outcome(Status.VIOLATED, tuple(violated + review))
    return Outcome.from_violations(review, status_if_any=Status.NEEDS_REVIEW)


# ---- ID 10: Use pools consistently ---------------------------------------

def _id10_applies(model: Model) -> bool:
    return len(model.pools) > 1  # a collaboration of several pools


def _id10_check(model: Model, config: Config) -> Outcome:
    size = {p.id: sum(1 for e in model.elements if e.pool_id == p.id) for p in model.pools}
    main = max(model.pools, key=lambda p: size[p.id])  # ties: the first pool in the file
    linked = {model.pool_of(m.source) for m in model.message_flows}
    linked |= {model.pool_of(m.target) for m in model.message_flows}
    violated, review = [], []
    for pool in model.pools:
        label = pool.name or pool.id
        if pool.id not in linked:
            violated.append(Violation(
                element_id=pool.id,
                message=f"Pool '{label}' has no message flow to any other pool.",
                measured="0 message flows", threshold=">= 1 message flow",
                suggestion="Show how this participant talks to the others with a message flow, or remove the pool.",
                pesan=f"Pool '{label}' tidak punya message flow ke pool lain.",
                saran="Tunjukkan bagaimana partisipan ini berkomunikasi dengan yang lain lewat message flow, atau hapus pool-nya.",
            ))
        if pool.id != main.id and size[pool.id] > 0:
            review.append(Violation(
                element_id=pool.id,
                message=f"Pool '{label}' shows its internal process, but it is not the main pool '{main.name or main.id}'.",
                measured=f"{size[pool.id]} elements inside", threshold="black-box pool for external participants",
                suggestion="If this is an external participant, draw it as an empty (black-box) pool and keep only the message flows.",
                pesan=f"Pool '{label}' menampilkan proses internalnya, padahal bukan pool utama '{main.name or main.id}'.",
                saran="Jika ini partisipan eksternal, gambar sebagai pool kosong (black-box) dan simpan hanya message flow-nya.",
            ))
    return _violated_or_review(violated, review)


# ---- ID 11: Use lanes consistently ---------------------------------------

LANE_WORK_EVENTS = frozenset({"intermediateCatchEvent", "intermediateThrowEvent", "boundaryEvent"})


def _id11_applies(model: Model) -> bool:
    return bool(model.lanes)


def _id11_check(model: Model, config: Config) -> Outcome:
    parents = {lane.parent_id for lane in model.lanes}
    violations = []
    # A lane with child lanes holds no elements itself: judge it through its children.
    for lane in (lane for lane in model.lanes if lane.id not in parents):
        has_work = any(
            e.lane_id == lane.id and (e.is_activity or e.type in LANE_WORK_EVENTS)
            for e in model.elements
        )
        if not has_work:
            violations.append(Violation(
                element_id=lane.id,
                message=f"Lane '{lane.name or lane.id}' has no activity and no intermediate event.",
                measured="0 activities or intermediate events", threshold=">= 1",
                suggestion="Remove the lane, or move the work this role does into it.",
                pesan=f"Lane '{lane.name or lane.id}' tidak berisi aktivitas atau intermediate event.",
                saran="Hapus lane ini, atau pindahkan pekerjaan peran ini ke dalamnya.",
            ))
    return Outcome.from_violations(violations)


# ---- ID 14: Use end events consistently ----------------------------------

def _has_end_events(model: Model) -> bool:
    return any(e.type == "endEvent" for e in model.elements)


def _id14_check(model: Model, config: Config) -> Outcome:
    violated, review = [], []
    for scope in model.scopes():
        ends = [e for e in model.children_of(scope) if e.type == "endEvent"]
        if len(ends) < 2:
            continue
        by_label: dict[str, list] = {}
        for e in ends:
            if e.name:
                by_label.setdefault(e.name.casefold(), []).append(e)
        same = [group for group in by_label.values() if len(group) > 1]
        if same:
            violated += [
                Violation(
                    element_id=e.id,
                    message=f"End events with the same label '{e.name}' describe the same end state.",
                    measured=f"{len(group)} end events", threshold=1,
                    suggestion="Merge them into one end event.",
                    pesan=f"End event dengan label yang sama '{e.name}' menggambarkan status akhir yang sama.",
                    saran="Gabungkan menjadi satu end event.",
                )
                for group in same for e in group
            ]
            continue
        review += [
            Violation(
                element_id=e.id,
                message=f"'{scope}' has {len(ends)} end events; check whether any of them mean the same end state.",
                measured=len(ends), threshold=1,
                suggestion="Merge end events that mean the same state; give distinct ones clear, different labels.",
                pesan=f"'{scope}' punya {len(ends)} end event; periksa apakah ada yang berarti status akhir yang sama.",
                saran="Gabungkan end event yang berarti status yang sama; beri label yang jelas dan berbeda untuk yang memang berbeda.",
            )
            for e in ends
        ]
    return _violated_or_review(violated, review)


# ---- ID 15: Restrict usage of terminate end events -----------------------

def _id15_check(model: Model, config: Config) -> Outcome:
    violations = [
        Violation(
            element_id=e.id,
            message=f"'{e.name or e.id}' is a terminate end event.",
            measured="terminateEventDefinition", threshold="no terminate end events",
            suggestion="Use a plain end event; a terminate event also stops every other running branch, which readers easily miss.",
            pesan=f"'{e.name or e.id}' adalah terminate end event.",
            saran="Gunakan end event biasa; terminate event juga menghentikan semua cabang lain yang masih berjalan, dan ini mudah terlewat oleh pembaca.",
        )
        for e in model.elements
        if e.type == "endEvent" and "terminateEventDefinition" in e.event_definitions
    ]
    return Outcome.from_violations(violations)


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
                pesan=f"'{e.name or e.id}' memecah atau menggabungkan alur sendiri.",
                saran="Tambahkan gateway eksplisit sebelum (penggabungan) atau sesudah (percabangan) elemen ini.",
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
            pesan=f"Gateway eksklusif '{g.name or g.id}' digambar tanpa penanda X.",
            saran="Tampilkan penanda X agar pembaca bisa membedakan XOR dari gateway lain.",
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
            pesan=f"Gateway '{g.name or g.id}' bukan percabangan murni atau penggabungan murni.",
            saran="Gunakan dua gateway: satu untuk menggabungkan alur masuk, satu untuk bercabang.",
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
TRADE_OFF_ID14_ID = (
    " Jika cabang sengaja berakhir di end event yang berbeda (satu end event per hasil,"
    " yang dianjurkan ID 14), ini kompromi yang disengaja dan boleh diterima peninjau."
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
                    pesan=f"Percabangan '{label}' tidak punya gateway penggabung: cabangnya tidak pernah bertemu lagi.",
                    saran=f"Gabungkan cabang dengan {SHORT[split.type]} join sebelum melanjutkan." + TRADE_OFF_ID14_ID,
                ))
                continue
            join = model.element_by_id[join_id]
            if join.type != split.type:
                violations.append(Violation(
                    element_id=split.id,
                    message=f"{SHORT[split.type]} split '{label}' is closed by {SHORT[join.type]} join '{join.name or join_id}'.",
                    measured=f"split={SHORT[split.type]}, join={SHORT[join.type]}", threshold="same gateway type",
                    suggestion=f"Close the split with an {SHORT[split.type]} join so the reader sees the same logic open and close.",
                    pesan=f"Percabangan {SHORT[split.type]} '{label}' ditutup oleh gateway {SHORT[join.type]} '{join.name or join_id}'.",
                    saran=f"Tutup percabangan dengan {SHORT[split.type]} join agar pembaca melihat logika yang sama saat membuka dan menutup.",
                ))
            elif split.type == "parallelGateway":
                n_out, n_in = len(model.outgoing(split.id)), len(model.incoming(join_id))
                if n_in != n_out:
                    violations.append(Violation(
                        element_id=split.id,
                        message=f"AND split '{label}' opens {n_out} branches, but AND join '{join.name or join_id}' waits for {n_in}.",
                        measured=f"join in={n_in}, split out={n_out}", threshold="join in = split out",
                        suggestion="Give each AND split its own AND join with the same number of branches.",
                        pesan=f"Percabangan AND '{label}' membuka {n_out} cabang, tetapi AND join '{join.name or join_id}' menunggu {n_in}.",
                        saran="Beri setiap AND split AND join-nya sendiri dengan jumlah cabang yang sama.",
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
                pesan=f"Gateway '{g.name or g.id}' punya satu jalur masuk dan satu jalur keluar, jadi tidak memutuskan apa pun.",
                saran="Hapus gateway ini dan sambungkan alurnya langsung.",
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
            pesan=f"Gateway inklusif (OR) '{g.name or g.id}' sulit dipahami.",
            saran="Jika bisa, tulis ulang dengan gateway eksklusif (XOR) dan paralel (AND).",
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
                pesan=f"Percabangan '{g.name or g.id}' tidak punya default flow.",
                saran="Tandai cabang \"selain itu\" sebagai default flow.",
            ))
    return Outcome.from_violations(violations)


# ---- ID 24: Use message flows -------------------------------------------

CATCH_EVENTS = frozenset({"startEvent", "intermediateCatchEvent", "boundaryEvent"})


def _message_direction(e) -> str | None:
    """'in' if the element waits for a message, 'out' if it sends one."""
    if e.type == "sendTask":
        return "out"
    if e.type == "receiveTask":
        return "in"
    if e.is_event and "messageEventDefinition" in e.event_definitions:
        return "in" if e.type in CATCH_EVENTS else "out"
    return None


def _collapsed_sub_processes(model: Model) -> list:
    return [
        e for e in model.elements
        if e.type in SCOPE_TYPES and e.id in model.shape_by_id
        and model.shape_by_id[e.id].is_expanded is False
    ]


def _id24_applies(model: Model) -> bool:
    ends = {m.source for m in model.message_flows} | {m.target for m in model.message_flows}
    return (any(_message_direction(e) for e in model.elements)
            or any(s.id in ends for s in _collapsed_sub_processes(model)))


def _id24_check(model: Model, config: Config) -> Outcome:
    sends = {m.source for m in model.message_flows}
    receives = {m.target for m in model.message_flows}
    violations = []
    for e in model.elements:
        direction = _message_direction(e)
        if direction is None:
            continue
        has_flow = e.id in (receives if direction == "in" else sends)
        if not has_flow:
            word = "incoming" if direction == "in" else "outgoing"
            violations.append(Violation(
                element_id=e.id,
                message=f"'{e.name or e.id}' {'waits for' if direction == 'in' else 'sends'} a message, but no {word} message flow is drawn.",
                measured=f"0 {word} message flows", threshold=f">= 1 {word} message flow",
                suggestion="Draw the message flow to the other participant's pool (add a black-box pool for it if needed).",
                pesan=f"'{e.name or e.id}' {'menunggu' if direction == 'in' else 'mengirim'} pesan, tetapi tidak ada message flow {'masuk' if direction == 'in' else 'keluar'} yang digambar.",
                saran="Gambar message flow ke pool partisipan lain (tambahkan pool black-box jika perlu).",
            ))
    for sub in _collapsed_sub_processes(model):
        for direction, flows, other in (
            ("out", [m for m in model.message_flows if m.source == sub.id], "target"),
            ("in", [m for m in model.message_flows if m.target == sub.id], "source"),
        ):
            per_pool: dict = {}
            for m in flows:
                per_pool.setdefault(model.pool_of(getattr(m, other)), []).append(m)
            for pool, same in per_pool.items():
                if len(same) > 1:
                    violations.append(Violation(
                        element_id=sub.id,
                        message=f"Collapsed sub-process '{sub.name or sub.id}' has {len(same)} {'outgoing' if direction == 'out' else 'incoming'} message flows {'to' if direction == 'out' else 'from'} pool '{pool}'.",
                        measured=len(same), threshold=1,
                        suggestion="Combine them into one message flow, or expand the sub-process so readers see which step sends or receives each message.",
                        pesan=f"Sub-proses tertutup '{sub.name or sub.id}' punya {len(same)} message flow {'keluar ke' if direction == 'out' else 'masuk dari'} pool '{pool}'.",
                        saran="Gabungkan menjadi satu message flow, atau buka sub-prosesnya agar pembaca melihat langkah mana yang mengirim atau menerima setiap pesan.",
                    ))
    return Outcome.from_violations(violations)


GUIDELINES = [
    Guideline(10, "Use pools consistently", CATEGORY, _id10_applies, _id10_check, nama="Gunakan pool secara konsisten"),
    Guideline(11, "Use lanes consistently", CATEGORY, _id11_applies, _id11_check, nama="Gunakan lane secara konsisten"),
    Guideline(14, "Use end events consistently", CATEGORY, _has_end_events, _id14_check, nama="Gunakan end event secara konsisten"),
    Guideline(15, "Restrict usage of terminate end events", CATEGORY, _has_end_events, _id15_check, nama="Batasi terminate end event"),
    Guideline(16, "Use explicit gateways", CATEGORY, _id16_applies, _id16_check, nama="Gunakan gateway eksplisit"),
    Guideline(17, "Mark exclusive gateways", CATEGORY, _id17_applies, _id17_check, nama="Tandai gateway eksklusif"),
    Guideline(18, "Split and join flows consistently", CATEGORY, _has_gateways, _id18_check, nama="Pisah dan gabung alur secara konsisten"),
    Guideline(19, "Balance gateways", CATEGORY, _id19_applies, _id19_check, nama="Seimbangkan gateway"),
    Guideline(20, "Use meaningful gateways", CATEGORY, _has_gateways, _id20_check, nama="Gunakan gateway yang bermakna"),
    Guideline(21, "Minimize inclusive OR gateways", CATEGORY, _has_gateways, _id21_check, nama="Minimalkan gateway inklusif (OR)"),
    Guideline(22, "Use default flows", CATEGORY, _id22_applies, _id22_check, nama="Gunakan default flow"),
    Guideline(24, "Use message flows", CATEGORY, _id24_applies, _id24_check, nama="Gunakan message flow"),
]
