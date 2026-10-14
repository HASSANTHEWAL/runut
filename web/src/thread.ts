// The Celah tab as a conversation: what to show, in which order (no React here, so it is easy to test).
import type { Gap, GapQuestion, Result, UserAnswer } from "./types";

export type Source = { id: string; text: string };

export type ThreadItem =
  | { kind: "question"; gapId: string; text: string; sources: Source[] }                 // Runut asked (answered)
  | { kind: "answer"; answerId: string; text: string; by: string; at: string; choice: UserAnswer["choice"] }
  | { kind: "update"; answerId: string; elements: NonNullable<UserAnswer["elements"]>; before: number | null; after: number | null }
  | { kind: "ask"; gapId: string; text: string; options: string[]; sources: Source[] }  // the open question now
  | { kind: "offer"; open: number }                                                      // no question made yet
  | { kind: "done" };                                                                    // every gap answered

export function buildThread(result: Result, questions: Record<string, GapQuestion>): { items: ThreadItem[]; rest: Gap[] } {
  const text = new Map(result.sentences.map((s) => [s.id, s.text]));
  const sources = (ids: string[]) => ids.map((id) => ({ id, text: text.get(id) ?? "" }));
  const items: ThreadItem[] = [];

  for (const a of result.answers) {
    items.push({ kind: "question", gapId: a.gap_id, text: a.question, sources: sources(a.gap_sources) });
    items.push({ kind: "answer", answerId: a.id, text: a.answer, by: a.by, at: a.at, choice: a.choice });
    items.push({ kind: "update", answerId: a.id, elements: a.elements ?? [], before: a.score_before ?? null,
                 after: a.score_after ?? null });
  }

  const open = result.gaps.filter((g) => !g.answered_by);
  const next = open.find((g) => questions[g.id]);
  if (next) {
    const q = questions[next.id];
    items.push({ kind: "ask", gapId: next.id, text: q.question, options: q.options, sources: sources(next.sources) });
  } else if (open.length > 0) {
    items.push({ kind: "offer", open: open.length });
  } else if (result.answers.length > 0) {
    items.push({ kind: "done" });
  }
  return { items, rest: open.filter((g) => g !== next) };
}
