// The Celah tab: open gaps become multiple-choice questions; an answer becomes a
// source sentence J1, J2, ... and the model is regenerated from SOP + answers.
import { useEffect, useMemo, useState } from "react";
import { api, waitForJob } from "./api";
import { t, type Key, type Lang } from "./i18n";
import { elementsForGap } from "./logic";
import type { Gap, GapQuestion, Job, Result } from "./types";

interface Props {
  lang: Lang;
  result: Result;
  active: string | null;
  onPick: (gapId: string) => void;
  onResult: (result: Result) => void;
}

type Pick = { choice: number | "other" | null; other: string };
const NAME_KEY = "runut.answeredBy";

function loadName(): string {
  try { return localStorage.getItem(NAME_KEY) ?? ""; } catch { return ""; }
}

function saveName(name: string) {
  try { localStorage.setItem(NAME_KEY, name); } catch { /* private mode: fine */ }
}

export function GapsPanel({ lang, result, active, onPick, onResult }: Props) {
  const [questions, setQuestions] = useState<Record<string, GapQuestion>>({});
  const [picks, setPicks] = useState<Record<string, Pick>>({});
  const [by, setBy] = useState(loadName);
  const [job, setJob] = useState<{ kind: "questions" | "answer"; job: Job; started: number } | null>(null);
  const [, tick] = useState(0);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!job) return;
    const timer = setInterval(() => tick((n) => n + 1), 500);
    return () => clearInterval(timer);
  }, [job]);

  const open = result.gaps.filter((g) => !g.answered_by);
  const answered = result.gaps.filter((g) => g.answered_by);
  const answerOf = useMemo(() => Object.fromEntries(result.answers.map((a) => [a.id, a])), [result.answers]);
  const canAsk = result.kind === "sop" && result.analysis_id !== null;
  const busy = job !== null;
  const nextId = `J${result.answers.length + 1}`;
  const seconds = job ? Math.round((Date.now() - job.started) / 1000) : 0;

  async function makeQuestions() {
    if (!result.analysis_id) return;
    setError(null);
    setMessage(null);
    try {
      const { job_id } = await api.questions(result.analysis_id);
      const started = Date.now();
      const done = await waitForJob(job_id, (j) => setJob({ kind: "questions", job: j, started }));
      if (done.state === "error") throw new Error(done.error ?? "");
      const qs = done.result?.questions ?? [];
      setQuestions((prev) => ({ ...prev, ...Object.fromEntries(qs.map((q) => [q.gap_id, q])) }));
    } catch (e) {
      setError(t(lang, "questionsFailed", { error: (e as Error).message }));
    } finally {
      setJob(null);
    }
  }

  async function submit(gap: Gap, q: GapQuestion) {
    const pick = picks[gap.id];
    if (!result.analysis_id || !pick || pick.choice === null) return;
    const answer = pick.choice === "other" ? pick.other.trim() : q.options[pick.choice];
    if (!answer) return;
    setError(null);
    setMessage(null);
    saveName(by.trim());
    try {
      const { job_id } = await api.answer(result.analysis_id, {
        gap_id: gap.id, question: q.question, answer, choice: pick.choice === "other" ? "other" : "option", by: by.trim(),
      });
      const started = Date.now();
      const done = await waitForJob(job_id, (j) => setJob({ kind: "answer", job: j, started }));
      if (done.state === "error" || !done.result) throw new Error(done.error ?? "");
      const next = done.result as Result;
      const last = next.answers[next.answers.length - 1];
      setMessage(t(lang, "answerSaved", {
        id: last?.id ?? nextId, before: next.score_previous ?? "–", after: next.clarity.score.rounded ?? "–",
      }));
      onResult(next);
    } catch (e) {
      setError(t(lang, "answerFailed", { error: (e as Error).message }));
    } finally {
      setJob(null);
    }
  }

  if (result.gaps.length === 0 && result.answers.length === 0) return <p className="note">{t(lang, "noGaps")}</p>;

  const origin = (g: Gap) => (
    <span className={`origin ${g.origin}`}>
      {g.origin === "ai" ? t(lang, "originAi")
        : `${t(lang, "originRule")}${g.rule ? ` · ${t(lang, `rule_${g.rule}` as Key)}` : ""}`}
    </span>
  );
  const related = (g: Gap) => {
    const names = elementsForGap(g, result.elements).map((id) => result.elements[id].name || id);
    return <span className="rel">{t(lang, "related", { names: [...names, ...g.sources].join(" · ") })}</span>;
  };

  return (
    <>
      <p className="note" style={{ marginTop: 0 }}>{t(lang, "gapsIntro")}</p>
      <p className="note">
        {t(lang, "gapCounts", {
          ai: open.filter((g) => g.origin === "ai").length,
          rule: open.filter((g) => g.origin === "rule").length,
        })}
        {answered.length > 0 && <> · {t(lang, "answeredCount", { n: answered.length })}</>}
      </p>

      {canAsk && open.length > 0 && (
        <div className="qtools">
          <button className="btn btn-primary btn-small" disabled={busy} onClick={makeQuestions}>
            {t(lang, Object.keys(questions).length ? "remakeQuestions" : "makeQuestions", { n: open.length })}
          </button>
          <label className="byline-field">
            {t(lang, "answeredBy")}
            <input className="input" value={by} maxLength={80} placeholder={t(lang, "answeredByPh")}
              onChange={(e) => setBy(e.target.value)} />
          </label>
        </div>
      )}
      {job && (
        <div className="jobline" aria-live="polite">
          <span className="spin" aria-hidden="true">↻</span>{" "}
          {job.kind === "questions"
            ? t(lang, "makingQuestions", { s: seconds })
            : t(lang, "savingAnswer", { id: nextId, s: seconds,
              step: t(lang, ({ read: "stepRead", ai: "stepAi", check: "stepCheck", draw: "stepDraw", repair: "stepRepair" } as const)[
                job.job.steps.find((s) => s.state === "running")?.key ?? "ai"]) })}
        </div>
      )}
      {message && <div className="okline" role="status">{message}</div>}
      {error && <div className="error" role="alert">{error}</div>}

      {open.map((g) => {
        const q = questions[g.id];
        const pick = picks[g.id] ?? { choice: null, other: "" };
        const setPick = (p: Partial<Pick>) => setPicks((prev) => ({ ...prev, [g.id]: { ...pick, ...p } }));
        const ready = pick.choice !== null && (pick.choice !== "other" || pick.other.trim().length > 0);
        return (
          <div key={g.id} className={`gapcard${active === g.id ? " on" : ""}`}>
            <div className="gaphead" role="button" tabIndex={0} onClick={() => onPick(g.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onPick(g.id)}>
              {origin(g)}
              <p>{g.description}</p>
              {related(g)}
            </div>
            {q && (
              <fieldset className="question" disabled={busy}>
                <legend>{q.question}</legend>
                {q.options.map((o, i) => (
                  <label key={i} className="option">
                    <input type="radio" name={`q-${g.id}`} checked={pick.choice === i} onChange={() => setPick({ choice: i })} />
                    <span>{o}</span>
                  </label>
                ))}
                <label className="option">
                  <input type="radio" name={`q-${g.id}`} checked={pick.choice === "other"}
                    onChange={() => setPick({ choice: "other" })} />
                  <span>{t(lang, "other")}</span>
                </label>
                {pick.choice === "other" && (
                  <textarea className="input" rows={2} maxLength={500} placeholder={t(lang, "otherPh")} value={pick.other}
                    autoFocus onChange={(e) => setPick({ other: e.target.value })} />
                )}
                <button className="btn btn-primary btn-small" disabled={!ready || busy} onClick={() => submit(g, q)}>
                  {t(lang, "saveAnswer", { id: nextId })}
                </button>
              </fieldset>
            )}
          </div>
        );
      })}

      {answered.map((g) => {
        const a = g.answered_by ? answerOf[g.answered_by] : undefined;
        return (
          <div key={g.id} className={`gapcard done${active === g.id ? " on" : ""}`}>
            <div className="gaphead" role="button" tabIndex={0} onClick={() => onPick(g.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onPick(g.id)}>
              <span className="origin answered">{t(lang, "answeredBadge", { id: g.answered_by ?? "" })}</span>
              <p>{g.description}</p>
              {a && <p className="answer">→ {a.answer}</p>}
              {related(g)}
            </div>
          </div>
        );
      })}

      {result.answers.length > 0 && (
        <div className="history">
          <b>{t(lang, "historyTitle", { n: result.answers.length })}</b>
          <ol>
            {result.answers.map((a) => (
              <li key={a.id}>
                <span className="meta">
                  {a.id} · {new Date(a.at).toLocaleString(lang === "id" ? "id-ID" : "en-GB", { dateStyle: "medium", timeStyle: "short" })}
                  {" · "}{a.by}{" · "}{t(lang, "historyGap", { sources: a.gap_sources.join(", ") })}
                </span>
                <span>{a.question}</span>
                <span>→ {a.answer} <small>({t(lang, a.choice === "other" ? "choiceOther" : "choiceOption")})</small></span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </>
  );
}
