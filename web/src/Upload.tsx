import { useRef, useState } from "react";
import { t, type Lang } from "./i18n";
import type { Config } from "./types";
import { Arrow, UploadIcon } from "./ui";

interface Props {
  lang: Lang;
  config: Config | null;
  busy: boolean;
  error: string | null;
  onAnalyse: (file: File, fresh: boolean) => void;
  onExample: () => void;
}

const ACCEPT = [".txt", ".pdf", ".docx", ".bpmn"];

export function Upload({ lang, config, busy, error, onAnalyse, onExample }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [over, setOver] = useState(false);
  const [fresh, setFresh] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const maxMb = config?.max_upload_mb ?? 5;

  function choose(f: File | undefined) {
    if (!f) return;
    const ext = f.name.slice(f.name.lastIndexOf(".")).toLowerCase();
    // Checked here for a quick message; the server checks again, and decides.
    if (!ACCEPT.includes(ext)) return void (setFile(null), setProblem(t(lang, "badType")));
    if (f.size > maxMb * 1024 * 1024) return void (setFile(null), setProblem(t(lang, "tooBig", { mb: maxMb })));
    setProblem(null);
    setFile(f);
  }

  const isBpmn = file?.name.toLowerCase().endsWith(".bpmn");
  const ext = file ? file.name.slice(file.name.lastIndexOf(".") + 1) : "";

  return (
    <main className="page">
      <div className="split">
        <section>
          <p className="eyebrow">{t(lang, "step", { n: 1 })}</p>
          <h1>{t(lang, "uploadTitle")}</h1>
          <p className="lead">{t(lang, "uploadLead")}</p>

          {config?.warning && (
            <div className="warning" role="alert">
              <b>{t(lang, "warningTitle")}</b>
              {config.warning}
            </div>
          )}

          <div
            className={`drop${over ? " over" : ""}`}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); choose(e.dataTransfer.files[0]); }}
          >
            <UploadIcon />
            <h3>{t(lang, "dropTitle")}</h3>
            <p>{t(lang, "dropHint", { mb: maxMb })}</p>
            <button className="btn btn-outline teal" onClick={() => input.current?.click()}>{t(lang, "pick")}</button>
            <input ref={input} type="file" accept={ACCEPT.join(",")} hidden
              onChange={(e) => { choose(e.target.files?.[0]); e.target.value = ""; }} />
          </div>

          {(problem || error) && <div className="error" role="alert">{problem || error}</div>}

          {file && (
            <div className="card filecard">
              <div className="filetag">{ext}</div>
              <div>
                <div className="name">{file.name}</div>
                <div className="meta">{isBpmn ? t(lang, "fileBpmn") : t(lang, "fileSop")} · {(file.size / 1024).toFixed(0)} KB</div>
              </div>
              <div className="state">{isBpmn ? t(lang, "readyBpmn") : t(lang, "ready")}</div>
            </div>
          )}

          <div className="row" style={{ marginTop: file ? 0 : 32 }}>
            <button className="btn btn-primary" disabled={!file || busy} onClick={() => file && onAnalyse(file, fresh)}>
              {isBpmn ? t(lang, "checkBpmn") : t(lang, "analyse")} <Arrow />
            </button>
            <button className="btn btn-outline" disabled={busy} onClick={onExample} title={t(lang, "tryExampleHint")}>
              {t(lang, "tryExample")}
            </button>
            <span className="note">{t(lang, "original")}</span>
          </div>
          {file && !isBpmn && (
            <label className="check">
              <input type="checkbox" checked={fresh} onChange={(e) => setFresh(e.target.checked)} /> {t(lang, "fresh")}
            </label>
          )}
          {config?.provider && (
            <p className="note" style={{ marginTop: 20 }}>
              {t(lang, "providerLine", { provider: config.provider, model: config.model ?? "" })}
            </p>
          )}
          {config?.error && <div className="error">{config.error}</div>}
        </section>

        <aside className="card pad get">
          <h2>{t(lang, "getTitle")}</h2>
          <ol>
            {(["1", "2", "3", "4"] as const).map((n) => (
              <li key={n}>
                <span className="num">0{n}</span>
                <div>
                  <b>{t(lang, `get${n}t`)}</b>
                  <span>{t(lang, `get${n}`)}</span>
                </div>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </main>
  );
}
