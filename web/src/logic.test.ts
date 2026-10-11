import { describe, expect, it } from "vitest";
import { applyEdits, buildReport, categoryScores, elementsForGap, gapElementIds, reviewProgress } from "./logic";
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
    gaps: [{ description: "Tidak jelas", sources: ["K2"], origin: "ai", rule: null }],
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

  it("puts decisions, gaps and the checklist into the report", () => {
    const report = buildReport(result(), { T2: { decision: "edited", newName: "Kirim Formulir" } }, [true]);
    expect(report.elements.T2).toMatchObject({ decision: "edited", new_name: "Kirim Formulir", sources: ["K2"] });
    expect(report.elements.T1.decision).toBe("pending");
    expect(report.gaps[0]).toMatchObject({ description: "Tidak jelas", confirmed: true });
    expect(report.status).toBe("draft");
    expect(report.repairs.changes[0].fix).toBe("question_mark");
    expect(report.repairs.score_before.rounded).toBe(40);
  });
});

describe("i18n", () => {
  it("has the same keys in Bahasa Indonesia and English", () => {
    expect(Object.keys(STRINGS.en).sort()).toEqual(Object.keys(STRINGS.id).sort());
  });
});
