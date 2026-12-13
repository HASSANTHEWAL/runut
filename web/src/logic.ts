// Pure helpers (no React), so they are easy to test.
import type { Gap, GuidelineResult, Result, Review } from "./types";

/** Apply the consultant's "Ubah" label edits to the BPMN XML. */
export function applyEdits(xml: string, reviews: Record<string, Review>): string {
  const edits = Object.entries(reviews).filter(([, r]) => r.decision === "edited" && r.newName);
  if (edits.length === 0) return xml;
  const doc = new DOMParser().parseFromString(xml, "application/xml");
  for (const [id, r] of edits) {
    const el = [...doc.getElementsByTagName("*")].find((e) => e.getAttribute("id") === id);
    el?.setAttribute("name", r.newName!);
  }
  // Browsers differ on whether the serializer writes the declaration; write our own, on its own line.
  const body = new XMLSerializer().serializeToString(doc).replace(/^<\?xml[^>]*\?>\s*/, "");
  return `<?xml version="1.0" encoding="utf-8"?>\n${body}`;
}

/** Score per category, the same rule as Clarity: respected 1, needs_review 0.5. */
export function categoryScores(results: GuidelineResult[]) {
  const by = new Map<string, { points: number; applicable: number }>();
  for (const r of results) {
    if (r.status === "not_applicable") {
      if (!by.has(r.category)) by.set(r.category, { points: 0, applicable: 0 });
      continue;
    }
    const c = by.get(r.category) ?? { points: 0, applicable: 0 };
    c.points += r.status === "respected" ? 1 : r.status === "needs_review" ? 0.5 : 0;
    c.applicable += 1;
    by.set(r.category, c);
  }
  return [...by]
    .filter(([, c]) => c.applicable > 0)
    .map(([category, c]) => ({ category, score: Math.round((c.points / c.applicable) * 100), applicable: c.applicable }));
}

const SEVERITY: Record<GuidelineResult["status"], number> = { violated: 0, needs_review: 1, respected: 2, not_applicable: 3 };

/** Guidelines by category (first-seen order), problems first; with onlyProblems, only violated / needs_review. */
export function groupGuidelines(results: GuidelineResult[], onlyProblems: boolean): [string, GuidelineResult[]][] {
  const by = new Map<string, GuidelineResult[]>();
  for (const r of results) {
    if (onlyProblems && SEVERITY[r.status] > 1) continue;
    by.set(r.category, [...(by.get(r.category) ?? []), r]);
  }
  // Array sort is stable: within one status the original (guideline id) order stays.
  return [...by].map(([c, rows]) => [c, [...rows].sort((a, b) => SEVERITY[a.status] - SEVERITY[b.status])]);
}

export function isProblem(r: GuidelineResult) {
  return r.status === "violated" || r.status === "needs_review";
}

/** Elements that cite one of the gap's source sentences. */
export function elementsForGap(gap: Gap, elements: Result["elements"]): string[] {
  return Object.entries(elements)
    .filter(([, e]) => e.sources.some((s) => gap.sources.includes(s)))
    .map(([id]) => id);
}

/** Elements that cite one source sentence (K4, J1, ...): traceability from the text back to the diagram. */
export function elementsForSentence(sentenceId: string, elements: Result["elements"]): string[] {
  return Object.entries(elements).filter(([, e]) => e.sources.includes(sentenceId)).map(([id]) => id);
}

/** Every element touched by an open gap (shown with a "potensi celah" marker). */
export function gapElementIds(result: Result): Set<string> {
  return new Set(result.gaps.filter((g) => !g.answered_by).flatMap((g) => elementsForGap(g, result.elements)));
}

/** Gaps still open: not answered, and not ticked as confirmed (ticks are kept by gap id). */
export function openGaps(result: Result, checks: Record<string, boolean>) {
  return result.gaps.filter((g) => !g.answered_by && !checks[g.id]);
}

export function reviewProgress(result: Result, reviews: Record<string, Review>) {
  const ids = Object.keys(result.elements);
  const count = (d: Review["decision"]) => ids.filter((id) => reviews[id]?.decision === d).length;
  return {
    reviewed: ids.filter((id) => reviews[id]).length,
    total: ids.length,
    accepted: count("accepted"),
    edited: count("edited"),
    rejected: count("rejected"),
  };
}

/** The next element nobody has reviewed yet, after `current` in model order (wrapping round); null when all are done. */
export function nextUnreviewed(result: Result, reviews: Record<string, Review>, current: string | null): string | null {
  const ids = Object.keys(result.elements);
  const start = current ? ids.indexOf(current) + 1 : 0;
  for (let i = 0; i < ids.length; i++) {
    const id = ids[(start + i) % ids.length];
    if (!reviews[id]) return id;
  }
  return null;
}

/** The JSON report: model, sources, gaps, Clarity, and the consultant's review. */
export function buildReport(result: Result, reviews: Record<string, Review>, gapChecks: Record<string, boolean>) {
  const progress = reviewProgress(result, reviews);
  const allGapsConfirmed = openGaps(result, gapChecks).length === 0;
  const approved = progress.reviewed === progress.total && progress.rejected === 0 && allGapsConfirmed;
  return {
    generator: "Runut + Clarity",
    file: result.filename,
    process: result.process_name,
    source_of_answer: result.used,
    model: result.model,
    status: approved ? "approved_by_consultant" : "draft",
    review: progress,
    elements: Object.fromEntries(
      Object.entries(result.elements).map(([id, e]) => [id, {
        ...e,
        decision: reviews[id]?.decision ?? "pending",
        ...(reviews[id]?.newName ? { new_name: reviews[id]!.newName } : {}),
      }]),
    ),
    gaps: result.gaps.map((g) => ({ ...g, confirmed: Boolean(g.answered_by || gapChecks[g.id]) })),
    answers: result.answers, // the audit trail: who answered which gap, when, and how
    repairs: { score_before: result.clarity_before.score, score_after: result.clarity.score, changes: result.changes },
    sentences: result.sentences,
    clarity: result.clarity,
  };
}

/** Save text as a file in the browser. */
export function download(name: string, content: string | Blob, type: string) {
  const url = URL.createObjectURL(content instanceof Blob ? content : new Blob([content], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
