// The Celah tab as a conversation: Runut asks about one open gap at a time, the
// user replies (an option chip or "Lainnya"), and Runut answers with what changed.
// Each answer becomes a source sentence J1, J2, ... and the model is rebuilt.
import { useEffect, useMemo, useRef, useState } from "react";
import { api, waitForJob } from "./api";
import { t, type Key, type Lang } from "./i18n";
import { elementsForGap } from "./logic";
import { buildThread, type Source, type ThreadItem } from "./thread";
import type { Gap, GapQuestion, Job, Result } from "./types";

interface Props {
  lang: Lang;
  result: Result;
  active: string | null;
  onPick: (gapId: string) => void;
  onResult: (result: Result) => void;
}

const NAME_KEY = "runut.answeredBy";
const KIND: Record<string, Key> = { task: "kindTask", gateway: "kindGateway", event: "kindEvent" };
const STEP: Record<string, Key> = { read: "stepRead", ai: "stepAi", check: "stepCheck", draw: "stepDraw", repair: "stepRepair" };

function loadName(): string {
  try { return localStorage.getItem(NAME_KEY) ?? ""; } catch { return ""; }
}

function saveName(name: string) {
  try { localStorage.setItem(NAME_KEY, name); } catch { /* private mode: fine */ }
}

export function GapsPanel({ lang, result, active, onPick, onResult }: Props) {
  const [questions, setQuestions] = useState<Record<string, GapQuestion>>({});
  const [skipped, setSkipped] = useState<string[]>([]);
  const [choice, setChoice] = useState<number | "other" | null>(null);
  const [other, setOther] = useState("");
  const [by, setBy] = useState(loadName);
  const [job, setJob] = useState<{ kind: "questions" | "answer"; job: Job; started: number } | null>(null);
  const [, tick] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);

  // A skipped question waits at the back: the next open gap is asked first.
  const asked = useMemo(
    () => Object.fromEntries(Object.entries(questions).filter(([id]) => !skipped.includes(id))),
    [questions, skipped],
  );
  const { items, rest } = useMemo(() => buildThread(result, asked), [result, asked]);
  const ask = items.find((i): i is Extract<ThreadItem, { kind: "ask" }> => i.kind === "ask");
  // Busy from the click itself, not only from the first poll a second later:
  // otherwise a quick second click started a second job (and showed "Masih ada
  // analisis yang berjalan"). The ref also stops two clicks in the same instant.
  const [starting, setStarting] = useState(false);
  const inFlight = useRef(false);
  const busy = job !== null || starting;
  const begin = () => {
    if (inFlight.current) return false;
    inFlight.current = true;
    setStarting(true);
    return true;
  };
  const finish = () => {
    inFlight.current = false;
    setStarting(false);
    setJob(null);
  };
  const nextId = `J${result.answers.length + 1}`;
  const seconds = job ? Math.round((Date.now() - job.started) / 1000) : 0;
  const when = (iso: string) =>
    new Date(iso).toLocaleString(lang === "id" ? "id-ID" : "en-GB", { dateStyle: "medium", timeStyle: "short" });

  useEffect(() => {
    if (!job) return;
    const timer = setInterval(() => tick((n) => n + 1), 500);
    return () => clearInterval(timer);
  }, [job]);
  useEffect(() => { setChoice(null); setOther(""); }, [ask?.gapId]);  // a new question: nothing chosen
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [items.length, busy]);

  async function makeQuestions() {
    if (!result.analysis_id || !begin()) return;
    setError(null);
    try {
      const { job_id } = await api.questions(result.analysis_id);
      const started = Date.now();
      const done = await waitForJob(job_id, (j) => setJob({ kind: "questions", job: j, started }));
      if (done.state === "error") throw new Error(done.error ?? "");
      const qs = done.result?.questions ?? [];
      setQuestions((prev) => ({ ...prev, ...Object.fromEntries(qs.map((q) => [q.gap_id, q])) }));
      setSkipped([]);
    } catch (e) {
      setError(t(lang, "questionsFailed", { error: (e as Error).message }));
    } finally {
      finish();
    }
  }

  async function send() {
    if (!result.analysis_id || !ask || choice === null) return;
    const answer = choice === "other" ? other.trim() : ask.options[choice];
    if (!answer || !begin()) return;
    setError(null);
    saveName(by.trim());
    try {
      const { job_id } = await api.answer(result.analysis_id, {
        gap_id: ask.gapId, question: ask.text, answer, choice: choice === "other" ? "other" : "option", by: by.trim(),
      });
      const started = Date.now();
      const done = await waitForJob(job_id, (j) => setJob({ kind: "answer", job: j, started }));
      if (done.state === "error" || !done.result) throw new Error(done.error ?? "");
      onResult(done.result as Result);
    } catch (e) {
      setError(t(lang, "answerFailed", { error: (e as Error).message }));
    } finally {
      finish();
    }
  }

  if (result.kind !== "sop" || (result.gaps.length === 0 && result.answers.length === 0)) {
    return <p className="note">{t(lang, "noGaps")}</p>;
  }

  const sourceChips = (gapId: string, sources: Source[]) => sources.length > 0 && (
    <div className="chat-sources">
      {sources.map((s) => (
        <button key={s.id} className={`kchip${s.id.startsWith("J") ? " j" : ""}${active === gapId ? " on" : ""}`}
          title={s.text} onClick={() => onPick(gapId)}>
          <b>{s.id}</b> {s.text}
        </button>
      ))}
    </div>
  );

  const bubble = (item: ThreadItem, key: number) => {
    switch (item.kind) {
      case "question":
        return (
          <div key={key} className="msg runut">
            <span className="who">Runut</span>
            <p>{item.text}</p>
            {sourceChips(item.gapId, item.sources)}
          </div>
        );
      case "answer":
        return (
          <div key={key} className="msg user">
            <span className="who">{item.by} · {when(item.at)}</span>
            <p>{item.text}</p>
            <span className="tag">{item.answerId}{item.choice === "other" ? ` · ${t(lang, "choiceOther")}` : ""}</span>
          </div>
        );
      case "update":
        return (
          <div key={key} className="msg runut update">
            <span className="who">Runut</span>
            <p>{t(lang, "chatUpdate", { id: item.answerId })}</p>
            {item.elements.length > 0 ? (
              <ul>
                {item.elements.map((e) => (
                  <li key={e.id}><small>{KIND[e.kind] ? t(lang, KIND[e.kind]) : e.kind}</small> {e.name}</li>
                ))}
              </ul>
            ) : <p className="note">{t(lang, "chatNoElements", { id: item.answerId })}</p>}
            {item.before != null && item.after != null && (
              <p className="score-line">{t(lang, "chatScore", { before: item.before, after: item.after })}</p>
            )}
          </div>
        );
      case "ask":
        return (
          <div key={key} className="msg runut ask">
            <span className="who">Runut</span>
            <p>{item.text}</p>
            {sourceChips(item.gapId, item.sources)}
          </div>
        );
      case "offer":
        return (
          <div key={key} className="msg runut">
            <span className="who">Runut</span>
            <p>{t(lang, "chatOffer", { n: item.open })}</p>
            {result.analysis_id && (
              <button className="btn btn-primary btn-small" disabled={busy} onClick={makeQuestions}>
                {t(lang, "makeQuestions", { n: item.open })}
              </button>
            )}
          </div>
        );
      case "done":
        return (
          <div key={key} className="msg runut">
            <span className="who">Runut</span>
            <p>{t(lang, "chatDone")}</p>
          </div>
        );
    }
  };

  return (
    <>
      <p className="note" style={{ marginTop: 0 }}>{t(lang, "chatIntro")}</p>
      <div className="chat" aria-live="polite">
        {items.map(bubble)}
        {job && (
          <div className="msg runut typing">
            <span className="who">Runut</span>
            <p>
              <span className="dots" aria-hidden="true"><i /><i /><i /></span>{" "}
              {job.kind === "questions"
                ? t(lang, "makingQuestions", { s: seconds })
                : t(lang, "savingAnswer", { id: nextId, s: seconds,
                    step: t(lang, STEP[job.job.steps.find((s) => s.state === "running")?.key ?? "ai"]) })}
            </p>
          </div>
        )}
        {error && <div className="error" role="alert">{error}</div>}
        <div ref={end} />
      </div>

      {ask && (
        <div className="composer">
          <div className="chips" role="radiogroup" aria-label={ask.text}>
            {ask.options.map((o, i) => (
              <button key={i} role="radio" aria-checked={choice === i} className={`chip${choice === i ? " on" : ""}`}
                disabled={busy} onClick={() => setChoice(i)}>{o}</button>
            ))}
            <button role="radio" aria-checked={choice === "other"} className={`chip${choice === "other" ? " on" : ""}`}
              disabled={busy} onClick={() => setChoice("other")}>{t(lang, "other")}</button>
          </div>
          {choice === "other" && (
            <textarea className="input" rows={2} maxLength={500} placeholder={t(lang, "otherPh")} value={other}
              disabled={busy} autoFocus onChange={(e) => setOther(e.target.value)} />
          )}
          <div className="composer-row">
            <input className="input" value={by} maxLength={80} placeholder={t(lang, "answeredByPh")}
              aria-label={t(lang, "answeredBy")} disabled={busy} onChange={(e) => setBy(e.target.value)} />
            <button className="btn btn-primary btn-small" onClick={send}
              disabled={busy || choice === null || (choice === "other" && !other.trim())}>
              {t(lang, "send", { id: nextId })}
            </button>
          </div>
          <button className="linkbtn small" disabled={busy}
            onClick={() => setSkipped((prev) => [...prev, ask.gapId])}>{t(lang, "skip")}</button>
        </div>
      )}

      {rest.length > 0 && (
        <details className="rest" open={!ask}>
          <summary>{t(lang, "restGaps", { n: rest.length })}</summary>
          {rest.map((g) => <RestGap key={g.id} lang={lang} gap={g} result={result} active={active === g.id} onPick={onPick} />)}
        </details>
      )}
    </>
  );
}

function RestGap({ lang, gap, result, active, onPick }: {
  lang: Lang; gap: Gap; result: Result; active: boolean; onPick: (id: string) => void;
}) {
  const names = elementsForGap(gap, result.elements).map((id) => result.elements[id].name || id);
  return (
    <div className={`gapcard${active ? " on" : ""}`}>
      <div className="gaphead" role="button" tabIndex={0} onClick={() => onPick(gap.id)}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onPick(gap.id)}>
        <span className={`origin ${gap.origin}`}>
          {gap.origin === "ai" ? t(lang, "originAi")
            : `${t(lang, "originRule")}${gap.rule ? ` · ${t(lang, `rule_${gap.rule}` as Key)}` : ""}`}
        </span>
        <p>{gap.description}</p>
        <span className="rel">{t(lang, "related", { names: [...names, ...gap.sources].join(" · ") })}</span>
      </div>
    </div>
  );
}
