import { useMemo, useState } from "react";
import { t, type Lang } from "./i18n";
import { renderSvg, svgToPng } from "./image";
import { applyEdits, buildReport, download, reviewProgress } from "./logic";
import type { Result, Review } from "./types";

interface Props {
  lang: Lang;
  result: Result;
  reviews: Record<string, Review>;
  gapChecks: boolean[];
  setGapCheck: (i: number, on: boolean) => void;
}

function slug(text: string) {
  return text.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 60) || "model";
}

export function Export({ lang, result, reviews, gapChecks, setGapCheck }: Props) {
  const xml = useMemo(() => applyEdits(result.bpmn_xml, reviews), [result.bpmn_xml, reviews]);
  const report = buildReport(result, reviews, gapChecks);
  const p = reviewProgress(result, reviews);
  const base = slug(result.process_name ?? result.filename);
  const open = result.gaps.filter((_, i) => !gapChecks[i]).length;
  const els = Object.values(result.elements);
  const excerpt = xml.split("\n").slice(0, 16).join("\n") + "\n  …";
  const [busy, setBusy] = useState<"svg" | "png" | null>(null);
  const [imageError, setImageError] = useState<string | null>(null);

  // Same XML as the BPMN download (with the consultant's edits), drawn by bpmn-js.
  async function saveImage(kind: "svg" | "png") {
    setBusy(kind);
    setImageError(null);
    try {
      const svg = await renderSvg(xml);
      if (kind === "svg") download(`${base}.svg`, svg, "image/svg+xml");
      else download(`${base}.png`, await svgToPng(svg), "image/png");
    } catch (e) {
      setImageError(t(lang, "imageFailed", { error: (e as Error).message }));
    } finally {
      setBusy(null);
    }
  }

  return (
    <main className="page">
      <div className="split">
        <section>
          <p className="eyebrow">{t(lang, "step", { n: 3 })}</p>
          <h1>{open ? t(lang, "exportTitle", { n: open }) : t(lang, "exportTitleNone")}</h1>
          <p className="lead">{t(lang, "exportLead")}</p>
          <div className="row">
            <button className="btn btn-primary" onClick={() => download(`${base}.bpmn`, xml, "application/xml")}>
              ↓ {t(lang, "downloadXml")}
            </button>
            <button className="btn btn-outline" disabled={busy !== null} onClick={() => saveImage("svg")}>
              {t(lang, "downloadSvg")}
            </button>
            <button className="btn btn-outline" disabled={busy !== null} onClick={() => saveImage("png")}>
              {t(lang, "downloadPng")}
            </button>
            <button className="btn btn-outline" onClick={() => download(`${base}.report.json`, JSON.stringify(report, null, 2), "application/json")}>
              {t(lang, "downloadReport")}
            </button>
          </div>
          {imageError && <div className="error" role="alert">{imageError}</div>}
          <pre className="code"><span className="cap">{t(lang, "snippet", { file: `${base}.bpmn` })}</span>{excerpt}</pre>
        </section>

        <aside style={{ display: "grid", gap: 24 }}>
          <div className="card pad">
            <h2 style={{ margin: 0, fontSize: 22 }}>{t(lang, "summary")}</h2>
            <div className="stats">
              <div className="stat"><b>{new Set(els.filter((e) => e.actor).map((e) => e.actor)).size}</b><span>{t(lang, "actors")}</span></div>
              <div className="stat"><b>{els.filter((e) => e.kind === "task").length}</b><span>{t(lang, "activities")}</span></div>
              <div className="stat"><b>{els.filter((e) => e.kind === "gateway" && e.name).length}</b><span>{t(lang, "decisions")}</span></div>
              <div className="stat"><b>{els.filter((e) => e.sources.length).length}/{els.length}</b><span>{t(lang, "sourced")}</span></div>
            </div>
          </div>

          <div className="card pad">
            <h2 style={{ margin: 0, fontSize: 22 }}>{t(lang, "reviewTitle")}</h2>
            <p style={{ fontWeight: 600, margin: "14px 0 6px" }}>
              {report.status === "draft" ? t(lang, "statusDraft") : t(lang, "statusApproved")}
            </p>
            <p className="note" style={{ margin: 0 }}>
              {t(lang, "reviewCounts", { ...p, pending: p.total - p.reviewed })}
            </p>
            <p className="note">{t(lang, "approveHint")}</p>
          </div>

          {result.gaps.length > 0 && (
            <div className="card pad">
              <h2 style={{ margin: 0, fontSize: 22 }}>{t(lang, "beforeApproval")}</h2>
              <div className="checklist">
                {result.gaps.map((g, i) => (
                  <label key={i}>
                    <input type="checkbox" checked={Boolean(gapChecks[i])} onChange={(e) => setGapCheck(i, e.target.checked)} />
                    <span>{g.description}</span>
                  </label>
                ))}
              </div>
            </div>
          )}
        </aside>
      </div>
    </main>
  );
}
