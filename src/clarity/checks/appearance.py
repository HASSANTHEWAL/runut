"""Appearance guidelines (PRD table 8): ID 50."""

from __future__ import annotations

from statistics import median

from clarity.framework import Config, Guideline, Outcome, Violation
from clarity.model import Model, Shape

CATEGORY = "Appearance"


# ---- ID 50: Keep a standard format ---------------------------------------

def _activity_shapes(model: Model) -> list[Shape]:
    # An expanded sub-process is drawn big on purpose to hold its steps,
    # so it is not compared with ordinary activity boxes.
    return [
        model.shape_by_id[a.id] for a in model.activities
        if a.id in model.shape_by_id and model.shape_by_id[a.id].is_expanded is not True
    ]


def _id50_applies(model: Model) -> bool:
    return model.has_di and bool(model.shapes)


def _id50_check(model: Model, config: Config) -> Outcome:
    max_dev = config["max_size_deviation"]
    max_colours = config["max_fill_colors"]
    violations = []

    shapes = _activity_shapes(model)
    if shapes:
        mw = median(s.bounds.width for s in shapes)
        mh = median(s.bounds.height for s in shapes)
        for s in shapes:
            off = [
                (side, (value - mid) / mid)
                for side, value, mid in (("width", s.bounds.width, mw), ("height", s.bounds.height, mh))
                if mid and abs(value - mid) / mid > max_dev
            ]
            if off:
                what = ", ".join(f"{dev:+.0%} {side}" for side, dev in off)
                what_id = ", ".join(f"{dev:+.0%} {'lebar' if side == 'width' else 'tinggi'}" for side, dev in off)
                violations.append(Violation(
                    element_id=s.element_id,
                    message=f"Activity box is {s.bounds.width:g}x{s.bounds.height:g}, off the usual {mw:g}x{mh:g} ({what}).",
                    measured=what, threshold=f"within {max_dev:.0%} of the median size",
                    suggestion="Give all activity boxes the same size; a bigger box looks more important to readers.",
                    pesan=f"Kotak aktivitas berukuran {s.bounds.width:g}x{s.bounds.height:g}, berbeda dari ukuran umum {mw:g}x{mh:g} ({what_id}).",
                    saran="Samakan ukuran semua kotak aktivitas; kotak yang lebih besar terlihat lebih penting bagi pembaca.",
                ))

    first_use: dict[str, str] = {}
    for s in model.shapes:
        if s.fill and s.fill not in first_use:
            first_use[s.fill] = s.element_id
    if len(first_use) > max_colours:
        violations += [
            Violation(
                element_id=element_id,
                message=f"The diagram uses {len(first_use)} fill colours; this element is the first with {colour}.",
                measured=len(first_use), threshold=max_colours,
                suggestion="Use few colours, each with one meaning (e.g. one colour for manual steps), or none.",
                pesan=f"Diagram memakai {len(first_use)} warna isi; elemen ini yang pertama memakai {colour}.",
                saran="Pakai sedikit warna, masing-masing dengan satu arti (mis. satu warna untuk langkah manual), atau tanpa warna.",
            )
            for colour, element_id in first_use.items()
        ]
    return Outcome.from_violations(violations)


GUIDELINES = [
    Guideline(50, "Keep a standard format", CATEGORY, _id50_applies, _id50_check, nama="Pertahankan format standar"),
]
