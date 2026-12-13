import { describe, expect, it } from "vitest";
import { applyEdits, buildReport, categoryScores, elementsForGap, gapElementIds, elementsForSentence, groupGuidelines, nextUnreviewed, openGaps, reviewProgress } from "./logic";
import { STRINGS } from "./i18n";
import type { GuidelineResult, Result, Review } from "./types";

const XML = `<?xml version="1.0" encoding="utf-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" id="D">
  <bpmn:process id="P"><bpmn:task id="T1" name="Isi Formulir" /><bpmn:task id="T2" name="Kirim" /></bpmn:process>
</bpmn:definitions>`;

function result(partial: Partial<Result> = {}): Result {
  return {
    kind: "sop", filename: "sop.txt", process_name: "Proses", used: "example", provider: "gemini",
    model: "gemini-3.6-flash", sentences: [{ id: "K1", text: "a" }, { id: "K2", text: "b" }],
    elements: {
      T1: { kind: "task", name: "Isi Formulir", actor: "Karyawan", actor_inferred: false, added: false, sources: ["K1"] },
      T2: { kind: "task", name: "Kirim", actor: "Karyawan", actor_inferred: false, added: false, sources: ["K2"] },
      G1: { kind: "gateway", name: "Lengkap?", actor: null, actor_inferred: false, added: false, sources: ["K2"] },
    },
    gaps: [{ id: "Ca1", description: "Tidak jelas", sources: ["K2"], origin: "ai", rule: null, answered_by: null },
           { id: "Cb2", description: "Batas waktu?", sources: ["K1"], origin: "rule", rule: "deadline_without_late_path",
             answered_by: "J1" }],
    analysis_id: "a1", score_previous: null,
    answers: [{ id: "J1", gap_id: "Cb2", gap_sources: ["K1"], gap_origin: "rule", gap_rule: "deadline_without_late_path",
                gap_description: "Batas waktu?", question: "Jika terlambat?", answer: "Diingatkan", choice: "option",
                by: "Dayyan", at: "2026-10-14T09:30:00+00:00" }],
    dropped: [], bpmn_xml: XML,
    clarity: { score: { value: 50, rounded: 50, checked: 22, applicable: 2, total: 50, summary: "" }, results: [] },
    clarity_before: { score: { value: 40, rounded: 40, checked: 22, applicable: 2, total: 50, summary: "" }, results: [] },
    changes: [{ fix: "question_mark", element_id: "G1", pesan: "Tanda tanya ditambahkan", message: "Added" }],
    ...partial,
  };
}

describe("applyEdits", () => {
  it("renames edited elements and leaves the rest alone", () => {
    const out = applyEdits(XML, { T1: { decision: "edited", newName: 'Isi <Formulir> & "Klaim"' } });
    const doc = new DOMParser().parseFromString(out, "application/xml");
    const names = [...doc.getElementsByTagNameNS("*", "task")].map((t) => t.getAttribute("name"));
    expect(names).toEqual(['Isi <Formulir> & "Klaim"', "Kirim"]);
  });

  it("keeps the XML declaration on its own line", () => {
    const out = applyEdits(XML, { T1: { decision: "edited", newName: "Baru" } });
    expect(out.split("\n")[0]).toBe('<?xml version="1.0" encoding="utf-8"?>');
    expect(out.split("\n")[1].startsWith("<bpmn:definitions")).toBe(true);
  });

  it("returns the XML unchanged when nothing was edited", () => {
    expect(applyEdits(XML, { T1: { decision: "accepted" } })).toBe(XML);
  });
});

describe("categoryScores", () => {
  it("counts needs_review as half, like Clarity's score", () => {
    const results = [
      { gid: 1, category: "Labelling", status: "respected" },
      { gid: 2, category: "Labelling", status: "needs_review" },
      { gid: 3, category: "Notation", status: "violated" },
      { gid: 4, category: "Notation", status: "not_applicable" },
    ] as GuidelineResult[];
    expect(categoryScores(results)).toEqual([
      { category: "Labelling", score: 75, applicable: 2 },
      { category: "Notation", score: 0, applicable: 1 },
    ]);
  });
});

describe("gaps and elements", () => {
  it("links a gap to the elements that share its source sentences", () => {
    const r = result();
    expect(elementsForGap(r.gaps[0], r.elements)).toEqual(["T2", "G1"]);
    expect([...gapElementIds(r)]).toEqual(["T2", "G1"]);
  });
});

describe("review", () => {
  it("counts reviewed elements", () => {
    const reviews: Record<string, Review> = { T1: { decision: "accepted" }, G1: { decision: "rejected" } };
    expect(reviewProgress(result(), reviews)).toEqual({ reviewed: 2, total: 3, accepted: 1, edited: 0, rejected: 1 });
  });

  it("puts decisions, gaps, answers and the checklist into the report", () => {
    const report = buildReport(result(), { T2: { decision: "edited", newName: "Kirim Formulir" } }, { Ca1: true });
    expect(report.elements.T2).toMatchObject({ decision: "edited", new_name: "Kirim Formulir", sources: ["K2"] });
    expect(report.elements.T1.decision).toBe("pending");
    expect(report.gaps[0]).toMatchObject({ id: "Ca1", description: "Tidak jelas", confirmed: true });
    // An answered gap counts as closed; the answer history goes into the report.
    expect(report.gaps[1]).toMatchObject({ id: "Cb2", answered_by: "J1", confirmed: true });
    expect(report.answers[0]).toMatchObject({ id: "J1", by: "Dayyan", answer: "Diingatkan" });
    expect(report.status).toBe("draft");
    expect(report.repairs.changes[0].fix).toBe("question_mark");
    expect(report.repairs.score_before.rounded).toBe(40);
  });
});

describe("open gaps", () => {
  it("are the gaps not answered and not confirmed", () => {
    expect(openGaps(result(), {}).map((g) => g.id)).toEqual(["Ca1"]);
    expect(openGaps(result(), { Ca1: true })).toEqual([]);
  });

  it("checklist ticks follow the gap, not its place in the list", () => {
    const r = result();
    const moved = { ...r, gaps: [r.gaps[1], r.gaps[0]] };
    expect(openGaps(moved, { Ca1: true })).toEqual([]);
  });
});

describe("i18n", () => {
  it("has the same keys in Bahasa Indonesia and English", () => {
    expect(Object.keys(STRINGS.en).sort()).toEqual(Object.keys(STRINGS.id).sort());
  });
});

describe("guideline list", () => {
  const g = (gid: number, category: string, status: GuidelineResult["status"]): GuidelineResult =>
    ({ gid, name: `G${gid}`, nama: `G${gid}`, category, status, partial: false, violations: [] });
  const rows = [g(1, "General", "respected"), g(2, "General", "violated"), g(3, "Notation", "not_applicable"),
                g(4, "Notation", "needs_review"), g(5, "Labelling", "respected")];

  it("puts problems first inside each category, keeping the category order", () => {
    const groups = groupGuidelines(rows, false);
    expect(groups.map(([c]) => c)).toEqual(["General", "Notation", "Labelling"]);
    expect(groups[0][1].map((r) => r.gid)).toEqual([2, 1]);
    expect(groups[1][1].map((r) => r.gid)).toEqual([4, 3]);
  });

  it("shows only violated and needs-review rows when asked, and drops empty categories", () => {
    const groups = groupGuidelines(rows, true);
    expect(groups.map(([c, rs]) => [c, rs.map((r) => r.gid)])).toEqual([["General", [2]], ["Notation", [4]]]);
  });
});

describe("next element to review", () => {
  it("goes to the next unreviewed element after the current one, wrapping round", () => {
    const r = result();
    expect(nextUnreviewed(r, {}, null)).toBe("T1");
    expect(nextUnreviewed(r, {}, "T1")).toBe("T2");
    expect(nextUnreviewed(r, { T1: { decision: "accepted" } }, "T2")).toBe("G1");
    expect(nextUnreviewed(r, { T1: { decision: "accepted" } }, "G1")).toBe("T2");
  });

  it("is null once everything is reviewed", () => {
    const all: Record<string, Review> = { T1: { decision: "accepted" }, T2: { decision: "rejected" }, G1: { decision: "accepted" } };
    expect(nextUnreviewed(result(), all, "T1")).toBeNull();
  });
});

describe("elements for a sentence", () => {
  it("are the elements that cite it", () => {
    expect(elementsForSentence("K2", result().elements)).toEqual(["T2", "G1"]);
    expect(elementsForSentence("K9", result().elements)).toEqual([]);
  });
});
