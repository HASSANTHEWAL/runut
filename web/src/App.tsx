import { useCallback, useEffect, useRef, useState } from "react";
import { Analysis } from "./Analysis";
import { api } from "./api";
import { Export } from "./Export";
import { t, type Lang } from "./i18n";
import type { Config, Job, Result, Review } from "./types";
import { Upload } from "./Upload";
import { openGaps } from "./logic";
import { Header } from "./ui";
import { Workspace } from "./Workspace";

type Screen = "upload" | "analysis" | "workspace" | "export";

export function App() {
  const [lang, setLang] = useState<Lang>("id");
  const [screen, setScreen] = useState<Screen>("upload");
  const [config, setConfig] = useState<Config | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [reviews, setReviews] = useState<Record<string, Review>>({});
  const [gapChecks, setGapChecks] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [fileName, setFileName] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const poll = useRef<number | null>(null);

  useEffect(() => {
    api.config().then(setConfig).catch((e: Error) => setError(e.message));
  }, []);
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  // A new screen starts at the top (the browser kept the old screen's scroll).
  useEffect(() => { window.scrollTo(0, 0); }, [screen]);

  const stopPolling = () => { if (poll.current) window.clearInterval(poll.current); poll.current = null; };
  useEffect(() => stopPolling, []);

  const open = useCallback((r: Result) => {
    setResult(r);
    setReviews({});
    setGapChecks({});
  }, []);

  function follow(id: string) {
    stopPolling();
    poll.current = window.setInterval(async () => {
      try {
        const j = await api.job(id);
        setJob(j);
        if (j.state !== "running") {
          stopPolling();
          if (j.result) open(j.result);
        }
      } catch (e) {
        stopPolling();
        setJob((prev) => prev && { ...prev, state: "error", error: (e as Error).message });
      }
    }, 1000);
  }

  async function analyse(file: File, fresh: boolean) {
    setBusy(true);
    setFileName(file.name);
    setError(null);
    try {
      if (file.name.toLowerCase().endsWith(".bpmn")) {
        open(await api.check(file));
        setScreen("workspace");
      } else {
        const { job_id } = await api.generate(file, fresh);
        setJob({ id: job_id, state: "running", error: null, result: null,
          steps: (["read", "ai", "check", "draw", "repair"] as const).map((key) => ({ key, state: "waiting", seconds: null, detail: {} })) });
        setScreen("analysis");
        follow(job_id);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function example() {
    setBusy(true);
    setFileName(null);
    setError(null);
    try {
      const j = await api.example();
      setJob(j);
      if (j.result) open(j.result);
      setScreen("analysis");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function restart() {
    stopPolling();
    setScreen("upload");
    setJob(null);
  }

  const openGapCount = result ? openGaps(result, gapChecks).length : 0;

  /** A regenerated model (after an answer): keep the review of elements that still exist. */
  function update(r: Result) {
    setResult(r);
    setReviews((prev) => Object.fromEntries(Object.entries(prev).filter(([id]) => id in r.elements)));
  }
  const score = result?.clarity.score.rounded;

  return (
    <>
      <Header lang={lang} setLang={setLang}>
        {screen === "upload" && <span className="tagline">{t(lang, "tagline")}</span>}
        {screen === "analysis" && <span>{job?.result?.filename ?? fileName}</span>}
        {screen === "workspace" && result && (
          <>
            <span className="file">{result.filename}</span>
            {score != null && (
              <span className={`badge ${score >= 85 ? "green" : score >= 60 ? "amber" : "red"}`}>
                {t(lang, "badgeScore", { score: result.score_previous != null
                  ? `${result.score_previous} → ${score}`
                  : result.changes.length ? `${result.clarity_before.score.rounded} → ${score}` : score })}
              </span>
            )}
            {result.changes.length > 0 && <span className="badge green">{t(lang, "badgeFixes", { n: result.changes.length })}</span>}
            {result.kind === "sop" && <span className="badge amber">{t(lang, "badgeGaps", { n: openGapCount })}</span>}
            <button className="btn btn-primary btn-small" onClick={() => setScreen("export")}>{t(lang, "export")} ↓</button>
          </>
        )}
        {screen === "export" && (
          <button className="linkbtn" style={{ fontSize: 16 }} onClick={() => setScreen("workspace")}>{t(lang, "back")}</button>
        )}
      </Header>

      {screen === "upload" && (
        <Upload lang={lang} config={config} busy={busy} error={error} onAnalyse={analyse} onExample={example} />
      )}
      {screen === "analysis" && job && (
        <Analysis lang={lang} job={job} onOpen={() => setScreen("workspace")} onRestart={restart} />
      )}
      {screen === "workspace" && result && (
        <Workspace lang={lang} result={result} reviews={reviews} onResult={update}
          setReview={(id, r) => setReviews((prev) => {
            const next = { ...prev };
            if (r) next[id] = r; else delete next[id];
            return next;
          })} />
      )}
      {screen === "export" && result && (
        <Export lang={lang} result={result} reviews={reviews} gapChecks={gapChecks}
          setGapCheck={(id, on) => setGapChecks((prev) => ({ ...prev, [id]: on }))} />
      )}
    </>
  );
}
