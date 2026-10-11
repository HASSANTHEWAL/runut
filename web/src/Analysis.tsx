import { useEffect, useRef, useState } from "react";
import { t, type Key, type Lang } from "./i18n";
import type { Job, JobStep } from "./types";
import { Arrow, CheckIcon } from "./ui";

interface Props {
  lang: Lang;
  job: Job;
  onOpen: () => void;
  onRestart: () => void;
}

const TITLES: Record<JobStep["key"], Key> = {
  read: "stepRead", ai: "stepAi", check: "stepCheck", draw: "stepDraw", repair: "stepRepair",
};

function detail(lang: Lang, step: JobStep, job: Job): string {
  const d = step.detail as Record<string, any>;
  const model = job.result?.model ?? (d.model as string) ?? "AI";
  if (step.state === "running" && step.key === "ai") return t(lang, "aiWaiting", { model });
  if (step.state !== "done") return "";
  switch (step.key) {
    case "read": return t(lang, "readDone", { n: d.sentences });
    case "ai": return t(lang, d.used === "example" ? "aiExample" : d.used === "cache" ? "aiCache" : "aiNew", { model });
    case "check": return t(lang, "checkDone", { dropped: d.dropped, gaps: d.gaps, ai: d.gaps_ai ?? d.gaps, rule: d.gaps_rule ?? 0 });
    case "draw": return t(lang, "drawDone", { lanes: d.lanes, score: d.score ?? "–" });
    case "repair": return d.changes
      ? t(lang, "repairDone", { n: d.changes, before: d.before ?? "–", after: d.after ?? "–" })
      : t(lang, "repairNone");
  }
}

/** Seconds per step: the server's figure once done, a live count while running. */
function useSeconds(job: Job): Record<string, number | null> {
  const started = useRef<Record<string, number>>({});
  const [, tick] = useState(0);
  useEffect(() => {
    if (job.state !== "running") return;
    const timer = setInterval(() => tick((n) => n + 1), 250);
    return () => clearInterval(timer);
  }, [job.state]);
  const out: Record<string, number | null> = {};
  for (const s of job.steps) {
    if (s.state === "running") {
      started.current[s.key] ??= Date.now();
      out[s.key] = (Date.now() - started.current[s.key]) / 1000;
    } else out[s.key] = s.seconds;
  }
  return out;
}

export function Analysis({ lang, job, onOpen, onRestart }: Props) {
  const seconds = useSeconds(job);
  const title = job.state === "running" ? "analysing" : job.state === "done" ? "analysed" : "analysisFailed";
  const isExample = job.result?.used === "example";
  return (
    <main className="page narrow">
      <p className="eyebrow">{t(lang, "step", { n: 2 })}</p>
      <h1>{t(lang, title)}</h1>
      <p className="lead">{t(lang, isExample ? "exampleLead" : "analysisLead")}</p>

      <div className="steps" aria-live="polite">
        {job.steps.map((s) => (
          <div className="card stepcard" key={s.key}>
            <div className={`stepicon ${s.state}`}>
              {s.state === "done" && <CheckIcon />}
              {s.state === "running" && <span className="spin" aria-hidden="true">↻</span>}
              {s.state === "failed" && <b aria-hidden="true">!</b>}
            </div>
            <div>
              <b>{t(lang, TITLES[s.key])}</b>
              <div className="detail">{detail(lang, s, job)}</div>
            </div>
            <span className="secs">
              {seconds[s.key] != null ? t(lang, "seconds", { s: seconds[s.key]!.toFixed(seconds[s.key]! < 10 ? 1 : 0) }) : ""}
            </span>
          </div>
        ))}
      </div>

      {job.state === "error" && <div className="error" role="alert">{job.error}</div>}
      <div className="row">
        {job.state === "done" && (
          <button className="btn btn-primary" onClick={onOpen}>{t(lang, "openWorkspace")} <Arrow /></button>
        )}
        {job.state === "error" && <button className="btn btn-primary" onClick={onRestart}>{t(lang, "tryAgain")}</button>}
        <button className="linkbtn" onClick={onRestart}>{t(lang, "changeDoc")}</button>
      </div>
    </main>
  );
}
