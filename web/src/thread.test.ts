import { describe, expect, it } from "vitest";
import { buildThread } from "./thread";
import type { GapQuestion, Result } from "./types";

function result(partial: Partial<Result> = {}): Result {
  return {
    analysis_id: "a1", score_previous: 88, kind: "sop", filename: "p.txt", process_name: "P", used: "ai",
    provider: "claude-code", model: "sonnet",
    sentences: [{ id: "K13", text: "Direktur Keuangan harus menyetujui." }, { id: "K17", text: "Gudang memeriksa barang." },
                { id: "J1", text: "Jawaban pengguna untuk celah K13: ..." }],
    elements: {
      T_PilihLain: { kind: "task", name: "Memilih Pemasok Lain", actor: "Bagian Pengadaan", actor_inferred: false, added: false, sources: ["J1"] },
    },
    gaps: [
      { id: "Ca", description: "Jika Direktur menolak?", sources: ["K13"], origin: "ai", rule: null, answered_by: "J1" },
      { id: "Cb", description: "Jika barang rusak?", sources: ["K17"], origin: "ai", rule: null, answered_by: null },
      { id: "Cc", description: "Batas waktu?", sources: ["K13"], origin: "rule", rule: "deadline_without_late_path", answered_by: null },
    ],
    answers: [{ id: "J1", gap_id: "Ca", gap_sources: ["K13"], gap_origin: "ai", gap_rule: null, gap_description: "Jika Direktur menolak?",
                question: "Apa yang terjadi jika Direktur menolak?", answer: "Pilih pemasok lain", choice: "option",
                by: "Dayyan", at: "2026-10-14T09:30:00+00:00", score_before: 88, score_after: 91,
                elements: [{ id: "T_PilihLain", name: "Memilih Pemasok Lain", kind: "task" }] }],
    dropped: [], bpmn_xml: "",
    clarity: { score: { value: 91, rounded: 91, checked: 22, applicable: 20, total: 50, summary: "" }, results: [] },
    clarity_before: { score: { value: 91, rounded: 91, checked: 22, applicable: 20, total: 50, summary: "" }, results: [] },
    changes: [],
    ...partial,
  };
}

const Q: Record<string, GapQuestion> = {
  Cb: { gap_id: "Cb", question: "Apa yang dilakukan jika barang rusak?", options: ["Dikembalikan", "Ditegur"] },
};

describe("buildThread", () => {
  it("replays each answer as question, reply and Runut's update, then asks the next open gap", () => {
    const { items, rest } = buildThread(result(), Q);
    expect(items.map((i) => i.kind)).toEqual(["question", "answer", "update", "ask"]);
    const [question, answer, update, ask] = items;
    expect(question).toMatchObject({ gapId: "Ca", text: "Apa yang terjadi jika Direktur menolak?",
                                     sources: [{ id: "K13", text: "Direktur Keuangan harus menyetujui." }] });
    expect(answer).toMatchObject({ answerId: "J1", text: "Pilih pemasok lain", by: "Dayyan", choice: "option" });
    expect(update).toMatchObject({ answerId: "J1", before: 88, after: 91,
                                   elements: [{ id: "T_PilihLain", name: "Memilih Pemasok Lain", kind: "task" }] });
    expect(ask).toMatchObject({ gapId: "Cb", text: "Apa yang dilakukan jika barang rusak?", options: ["Dikembalikan", "Ditegur"],
                                sources: [{ id: "K17", text: "Gudang memeriksa barang." }] });
    // Only one question at a time; the other open gap waits below the chat.
    expect(rest.map((g) => g.id)).toEqual(["Cc"]);
  });

  it("offers to make questions when the next open gap has none yet", () => {
    const { items, rest } = buildThread(result(), {});
    expect(items.map((i) => i.kind)).toEqual(["question", "answer", "update", "offer"]);
    expect(items[3]).toMatchObject({ open: 2 });
    expect(rest.map((g) => g.id)).toEqual(["Cb", "Cc"]);
  });

  it("asks the first open gap that has a question", () => {
    const { items } = buildThread(result(), { Cc: { gap_id: "Cc", question: "Jika terlambat?", options: ["a", "b"] } });
    expect(items[3]).toMatchObject({ kind: "ask", gapId: "Cc" });
  });

  it("says all gaps are answered when none is open", () => {
    const r = result({ gaps: [result().gaps[0]] });
    expect(buildThread(r, {}).items.map((i) => i.kind)).toEqual(["question", "answer", "update", "done"]);
  });

  it("starts with the offer when nothing was answered yet", () => {
    const r = result({ answers: [], gaps: result().gaps.slice(1) });
    expect(buildThread(r, {}).items.map((i) => i.kind)).toEqual(["offer"]);
  });
});
