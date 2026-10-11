"""Labelling guidelines (PRD table 6): ID 26, 27 and 30 (code part only), ID 32, 34."""

from __future__ import annotations

import re

from clarity.framework import Config, Guideline, Outcome, Status, Violation
from clarity.model import Element, Model

CATEGORY = "Labelling"


def _norm(label: str) -> str:
    return re.sub(r"\s+", " ", label).strip().casefold()


# ---- ID 26: Document minor details (code part) ---------------------------

def _id26_applies(model: Model) -> bool:
    return bool(model.activities)


def _id26_check(model: Model, config: Config) -> Outcome:
    max_words = config["max_label_words"]
    max_ratio = config["max_annotation_ratio"]
    candidates = []
    for a in model.activities:
        words = len(a.name.split()) if a.name else 0
        if words > max_words:
            candidates.append(Violation(
                element_id=a.id,
                message=f"Label '{a.name}' has {words} words; it may carry details that belong in documentation.",
                measured=words, threshold=max_words,
                suggestion="Keep a short verb + object label (e.g. 'Discuss Amendment') and move the details into the activity's documentation.",
                pesan=f"Label '{a.name}' terdiri dari {words} kata; mungkin memuat detail yang sebaiknya ada di documentation.",
                saran="Pakai label singkat kata kerja + objek (mis. 'Diskusikan Amandemen') dan pindahkan detailnya ke documentation aktivitas.",
            ))
    ratio = len(model.text_annotations) / len(model.activities)
    if ratio > max_ratio:
        candidates.append(Violation(
            element_id=model.processes[0].id,
            message=f"{len(model.text_annotations)} text annotations for {len(model.activities)} activities: details may belong in documentation.",
            measured=f"{ratio:.0%}", threshold=f"{max_ratio:.0%}",
            suggestion="Move notes that describe one activity into that activity's documentation.",
            pesan=f"{len(model.text_annotations)} text annotation untuk {len(model.activities)} aktivitas: detailnya mungkin sebaiknya ada di documentation.",
            saran="Pindahkan catatan yang menjelaskan satu aktivitas ke documentation aktivitas itu.",
        ))
    # Code finds candidates only; whether a detail is "minor" needs a person (or AI, Phase 5).
    return Outcome.from_violations(candidates, status_if_any=Status.NEEDS_REVIEW)


# ---- ID 27: Use a labeling convention (code part) ------------------------

def _is_kind(e: Element, kinds: set[str]) -> bool:
    return (
        ("activity" in kinds and e.is_activity)
        or ("event" in kinds and e.is_event)
        or ("gateway" in kinds and e.is_gateway)
    )


def _labelled_targets(model: Model, config: Config) -> list[Element]:
    kinds = set(config.get("apply_to", ["activity", "event", "gateway"]))
    return [e for e in model.elements if e.name and _is_kind(e, kinds)]


def _id27_applies(model: Model) -> bool:
    return any(e.name and (e.is_activity or e.is_event or e.is_gateway) for e in model.elements)


def _label_problems(label: str, config: Config) -> list[tuple[str, str]]:
    """Return (word, reason) pairs for every problem word in a label."""
    conjunctions = {w.casefold() for w in config["conjunctions"]}
    type_words = {w.casefold() for w in config["element_type_words"]}
    max_caps = config["abbreviation_max_caps"]
    max_dotted = config["abbreviation_max_dotted"]
    known = {w.casefold() for w in config["known_abbreviations"]}

    problems = []
    words = label.split()
    for i, raw in enumerate(words):
        word = raw.strip(",;:!?()\"'")
        # A full stop that ends the label is punctuation ("Cek data."),
        # unless the word is a known abbreviation ("Arsipkan surat dll.").
        if i == len(words) - 1 and word.endswith(".") and word.casefold() not in known:
            word = word.rstrip(".")
        bare = word.rstrip(".").casefold()
        if bare in conjunctions:
            problems.append((word, "conjunction: the label may describe two activities"))
        elif bare in type_words:
            problems.append((word, "element type word: the shape already shows the type"))
        elif re.fullmatch(rf"[A-Z]{{2,{max_caps}}}", word):
            problems.append((word, "abbreviation: readers may not know it"))
        elif re.fullmatch(rf"[A-Za-z]{{1,{max_dotted - 1}}}\.", word):
            problems.append((word, "abbreviation: readers may not know it"))
    return problems


REASON_ID = {
    "conjunction: the label may describe two activities": "kata sambung: label mungkin menggambarkan dua aktivitas",
    "element type word: the shape already shows the type": "kata jenis elemen: bentuknya sudah menunjukkan jenisnya",
    "abbreviation: readers may not know it": "singkatan: pembaca mungkin tidak mengetahuinya",
}


def _id27_check(model: Model, config: Config) -> Outcome:
    violations = []
    for e in _labelled_targets(model, config):
        for word, reason in _label_problems(e.name, config):
            violations.append(Violation(
                element_id=e.id,
                message=f"Label '{e.name}' contains '{word}' ({reason}).",
                measured=word, threshold="no conjunctions, type words or abbreviations",
                suggestion="Use a short verb + object label, e.g. 'Verifikasi Dokumen'. Write abbreviations in full; split two actions into two activities.",
                pesan=f"Label '{e.name}' mengandung '{word}' ({REASON_ID[reason]}).",
                saran="Pakai label singkat kata kerja + objek, mis. 'Verifikasi Dokumen'. Tulis singkatan secara lengkap; pecah dua tindakan menjadi dua aktivitas.",
            ))
    return Outcome.from_violations(violations)


# ---- ID 30: Labelling activities (code part) -----------------------------

def _id30_applies(model: Model) -> bool:
    return bool(model.activities)


def _id30_check(model: Model, config: Config) -> Outcome:
    violations = []
    by_label: dict[str, list[Element]] = {}
    for a in model.activities:
        if not a.name:
            violations.append(Violation(
                element_id=a.id, message="Activity has no label.",
                measured="no label", threshold="a verb + object label",
                suggestion="Give the activity a verb + object label, e.g. 'Periksa Dokumen'.",
                pesan="Aktivitas tidak punya label.",
                saran="Beri aktivitas label kata kerja + objek, mis. 'Periksa Dokumen'.",
            ))
        elif a.type != "callActivity":  # call activities may reuse the called process's name
            by_label.setdefault(_norm(a.name), []).append(a)
    for same in by_label.values():
        if len(same) > 1:
            violations += [
                Violation(
                    element_id=a.id,
                    message=f"Label '{a.name}' is used by {len(same)} activities.",
                    measured=len(same), threshold=1,
                    suggestion="Make each label unique, or reuse the steps through one call activity.",
                    pesan=f"Label '{a.name}' dipakai oleh {len(same)} aktivitas.",
                    saran="Buat setiap label unik, atau pakai ulang langkahnya lewat satu call activity.",
                )
                for a in same
            ]
    return Outcome.from_violations(violations)


# ---- ID 32: Labelling start and end events -------------------------------

def _events_per_scope(model: Model) -> list[list[Element]]:
    """Groups of 2+ start events, or 2+ end events, in the same process or sub-process."""
    groups = []
    for scope in model.scopes():
        children = model.children_of(scope)
        for kind in ("startEvent", "endEvent"):
            same_kind = [e for e in children if e.type == kind]
            if len(same_kind) > 1:
                groups.append(same_kind)
    return groups


def _id32_applies(model: Model) -> bool:
    return bool(_events_per_scope(model))


def _id32_check(model: Model, config: Config) -> Outcome:
    violations = []
    for events in _events_per_scope(model):
        word = "start" if events[0].type == "startEvent" else "end"
        counts: dict[str, int] = {}
        for e in events:
            if e.name:
                counts[_norm(e.name)] = counts.get(_norm(e.name), 0) + 1
        for e in events:
            if not e.name:
                violations.append(Violation(
                    element_id=e.id,
                    message=f"One of {len(events)} {word} events has no label.",
                    measured="no label", threshold=f"a label on each of the {len(events)} {word} events",
                    suggestion=f"Name the state this {word} event stands for, e.g. 'Klaim ditolak'.",
                    pesan=f"Salah satu dari {len(events)} {word} event tidak punya label.",
                    saran=f"Namai status yang diwakili {word} event ini, mis. 'Klaim ditolak'.",
                ))
            elif counts[_norm(e.name)] > 1:
                violations.append(Violation(
                    element_id=e.id,
                    message=f"{counts[_norm(e.name)]} {word} events share the label '{e.name}'.",
                    measured=e.name, threshold="a different label for each",
                    suggestion=f"Give each {word} event a label that tells the states apart, or merge them if they are the same.",
                    pesan=f"{counts[_norm(e.name)]} {word} event memakai label yang sama '{e.name}'.",
                    saran=f"Beri setiap {word} event label yang membedakan statusnya, atau gabungkan jika memang sama.",
                ))
    return Outcome.from_violations(violations)


# ---- ID 34: Labelling XOR gateways ---------------------------------------

def _id34_applies(model: Model) -> bool:
    return any(
        g.type == "exclusiveGateway" or (g.type == "inclusiveGateway" and model.is_split(g.id))
        for g in model.gateways
    )


def _id34_check(model: Model, config: Config) -> Outcome:
    violations = []
    for g in model.gateways:
        is_xor = g.type == "exclusiveGateway"
        split = model.is_split(g.id)
        if is_xor and split and not (g.name and g.name.endswith("?")):
            violations.append(Violation(
                element_id=g.id,
                message=f"XOR split '{g.name or g.id}' is not labelled as a question.",
                measured=g.name or "no label", threshold="label ending with '?'",
                suggestion="Label the split with the question it decides, e.g. 'Dokumen lengkap?'.",
                pesan=f"Percabangan XOR '{g.name or g.id}' tidak diberi label pertanyaan.",
                saran="Beri label berupa pertanyaan yang diputuskan, mis. 'Dokumen lengkap?'.",
            ))
        if is_xor and model.is_join(g.id) and g.name:
            violations.append(Violation(
                element_id=g.id,
                message=f"XOR join is labelled '{g.name}'.",
                measured=g.name, threshold="no label on joins",
                suggestion="Remove the label: a join only merges paths and decides nothing.",
                pesan=f"XOR join diberi label '{g.name}'.",
                saran="Hapus labelnya: join hanya menggabungkan jalur dan tidak memutuskan apa pun.",
            ))
        if split and g.type in ("exclusiveGateway", "inclusiveGateway"):
            for f in model.outgoing(g.id):
                if not f.name and not f.is_default:
                    violations.append(Violation(
                        element_id=f.id,
                        message=f"Branch leaving '{g.name or g.id}' has no label.",
                        measured="no label", threshold="every non-default branch labelled",
                        suggestion="Label the branch with the answer, e.g. 'Ya' / 'Tidak'.",
                        pesan=f"Cabang dari '{g.name or g.id}' tidak punya label.",
                        saran="Beri label jawaban pada cabang, mis. 'Ya' / 'Tidak'.",
                    ))
    return Outcome.from_violations(violations)


GUIDELINES = [
    Guideline(26, "Document minor details", CATEGORY, _id26_applies, _id26_check, partial=True, nama="Dokumentasikan detail kecil"),
    Guideline(27, "Use a labeling convention", CATEGORY, _id27_applies, _id27_check, partial=True, nama="Gunakan konvensi pelabelan"),
    Guideline(30, "Labelling activities", CATEGORY, _id30_applies, _id30_check, partial=True, nama="Pelabelan aktivitas"),
    Guideline(32, "Labelling start and end events", CATEGORY, _id32_applies, _id32_check, nama="Pelabelan start dan end event"),
    Guideline(34, "Labelling XOR gateways", CATEGORY, _id34_applies, _id34_check, nama="Pelabelan gateway XOR"),
]
