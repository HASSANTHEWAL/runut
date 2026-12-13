import { useEffect, useMemo, useRef, useState } from "react";
import { Diagram } from "./Diagram";
import { GapsPanel } from "./GapsPanel";
import { t, type Key, type Lang } from "./i18n";
import { applyEdits, categoryScores, elementsForGap, elementsForSentence, gapElementIds, groupGuidelines, isProblem, nextUnreviewed, reviewProgress } from "./logic";
import type { Result, Review } from "./types";

interface Props {
  lang: Lang;
  result: Result;
  reviews: Record<string, Review>;
  setReview: (id: string, review: Review | null) => void;
  onResult: (result: Result) => void; // a regenerated model (after an answer)
}

type Tab = "evidence" | "gaps" | "verify";
const KIND: Record<string, Key> = { task: "kindTask", gateway: "kindGateway", event: "kindEvent" };

export function Workspace({ lang, result, reviews, setReview, onResult }: Props) {
  const [tab, setTab] = useState<Tab>(result.kind === "bpmn" ? "verify" : "evidence");
  const [selected, setSelected] = useState<string | null>(null);
  const [gapKey, setGapKey] = useState<string | null>(null);
  const [gid, setGid] = useState<number | null>(null);
  const [sentence, setSentence] = useState<string | null>(null); // a clicked K/J sentence

  const xml = useMemo(() => applyEdits(result.bpmn_xml, reviews), [result.bpmn_xml, reviews]);
  const gapIds = useMemo(() => gapElementIds(result), [result]);
  const addedIds = useMemo(() => Object.keys(result.elements).filter((id) => result.elements[id].added), [result]);
  const guideline = result.clarity.results.find((g) => g.gid === gid) ?? null;

  const highlight = useMemo(() => {
    if (tab === "verify" && guideline) {
      return { ids: [...new Set(guideline.violations.map((v) => v.element_id))], cls: `m-${guideline.status}` };
    }
    const gap = result.gaps.find((g) => g.id === gapKey);
    if (tab === "gaps" && gap) {
      return { ids: elementsForGap(gap, result.elements), cls: "m-gap-hit" };
    }
    if (tab === "evidence" && sentence) return { ids: elementsForSentence(sentence, result.elements), cls: "m-gap-hit" };
    return { ids: [] as string[], cls: "" };
  }, [tab, guideline, gapKey, sentence, result]);

  const litSentences = useMemo(() => {
    const gap = result.gaps.find((g) => g.id === gapKey);
    if (tab === "gaps" && gap) return new Set(gap.sources);
    if (sentence) return new Set([sentence]);
    if (selected) return new Set(result.elements[selected]?.sources ?? []);
    return new Set<string>();
  }, [tab, gapKey, selected, sentence, result]);

  function select(id: string | null) {
    setSelected(id);
    setSentence(null);
    if (id) setTab("evidence");
  }

  return (
    <main className="ws">
      <div className="ws-left">
        <section className="card pad">
          <div className="panel-head">
            <h2>{t(lang, "model", { name: result.process_name ?? result.filename })}</h2>
            <span className="hint">{t(lang, "clickHint")}</span>
          </div>
          <Diagram xml={xml} selected={selected} highlight={highlight} gapIds={gapIds} addedIds={addedIds}
            reviews={reviews} onSelect={select}
            labels={{ fit: t(lang, "fit"), zoomIn: t(lang, "zoomIn"), zoomOut: t(lang, "zoomOut"),
              expand: t(lang, "expand"), close: t(lang, "closeExpand") }} />
          <p className="note zoom-hint">{t(lang, "zoomHint")}</p>
          <div className="legend">
            <span><i />{t(lang, "legendSop")}</span>
            {addedIds.length > 0 && <span><i className="add" />{t(lang, "legendAdded")}</span>}
            {gapIds.size > 0 && <span><i className="gap" />{t(lang, "legendGap")}</span>}
            <span><i className="ok" />{t(lang, "legendAccepted")}</span>
            <span><i className="no" />{t(lang, "legendRejected")}</span>
            <span><i className="cl" />{t(lang, "legendClarity")}</span>
          </div>
        </section>

        {result.sentences.length > 0 && (
          <Sources lang={lang} result={result} lit={litSentences} picked={sentence}
            onPick={(sid) => { setSelected(null); setTab("evidence"); setSentence(sid === sentence ? null : sid); }} />
        )}
      </div>

      <aside className="card side">
        <nav className="tabs" role="tablist">
          {result.kind === "sop" && (
            <>
              <TabButton on={tab === "evidence"} onClick={() => setTab("evidence")}>{t(lang, "tabEvidence")}</TabButton>
              <TabButton on={tab === "gaps"} onClick={() => setTab("gaps")}>
                {t(lang, "tabGaps", { n: result.gaps.filter((g) => !g.answered_by).length })}
              </TabButton>
            </>
          )}
          <TabButton on={tab === "verify"} onClick={() => setTab("verify")}>{t(lang, "tabVerify")}</TabButton>
        </nav>
        <div className="side-body">
          {tab === "evidence" && (
            <Evidence lang={lang} result={result} id={selected} reviews={reviews} setReview={setReview} onSelect={select} />
          )}
          {tab === "gaps" && (
            <GapsPanel lang={lang} result={result} active={gapKey} onResult={onResult}
              onPick={(id) => setGapKey(id === gapKey ? null : id)} />
          )}
          {tab === "verify" && (
            <Verify lang={lang} result={result} active={gid} onPick={(g) => setGid(g === gid ? null : g)} />
          )}
        </div>
      </aside>
    </main>
  );
}

function TabButton({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return <button role="tab" aria-selected={on} className={`tab${on ? " on" : ""}`} onClick={onClick}>{children}</button>;
}

function Sources({ lang, result, lit, picked, onPick }: {
  lang: Lang; result: Result; lit: Set<string>; picked: string | null; onPick: (id: string) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Scroll only the list (scrollIntoView would also move the page away from the diagram).
    const list = box.current;
    const on = list?.querySelector<HTMLElement>(".sentence.on");
    if (!list || !on) return;
    const top = on.offsetTop; // the list is position: relative, so this is measured from the list
    if (top < list.scrollTop || top + on.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTo({ top: Math.max(0, top - 12), behavior: "smooth" });
    }
  }, [lit]);
  return (
    <section className="card pad">
      <div className="panel-head">
        <h2>{t(lang, "sources")}</h2>
        <span className="hint">{t(lang, "sentenceHint")} · {t(lang, "sourcesMeta", { n: result.sentences.length })}</span>
      </div>
      <div className="sentences" ref={box}>
        {result.sentences.map((s) => (
          <button key={s.id} className={`sentence${lit.has(s.id) ? " on" : ""}${s.id.startsWith("J") ? " j" : ""}`}
            aria-pressed={picked === s.id} onClick={() => onPick(s.id)}
            title={s.id.startsWith("J") ? t(lang, "answerSentence") : undefined}>
            <span className="k">{s.id}</span>
            <span>{s.text}</span>
            {picked === s.id && (
              <span className="cites">{t(lang, "citedBy", { n: elementsForSentence(s.id, result.elements).length })}</span>
            )}
          </button>
        ))}
      </div>
    </section>
  );
}

function Evidence({ lang, result, id, reviews, setReview, onSelect }: {
  lang: Lang; result: Result; id: string | null;
  reviews: Record<string, Review>; setReview: Props["setReview"]; onSelect: (id: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  useEffect(() => setEditing(false), [id]);
  const progress = reviewProgress(result, reviews);
  const next = nextUnreviewed(result, reviews, id);
  const pct = progress.total ? Math.round((progress.reviewed / progress.total) * 100) : 0;
  /** Record a decision, then move on to the next element nobody has reviewed. */
  const decide = (r: Review) => {
    if (!id) return;
    setReview(id, r);
    const after = nextUnreviewed(result, { ...reviews, [id]: r }, id);
    if (after) onSelect(after);
  };
  const header = (
    <div className="review-head">
      <div className="review-line">
        <span>{t(lang, "reviewed", progress)}</span>
        {next && next !== id && (
          <button className="btn btn-outline btn-small" onClick={() => onSelect(next)}>
            {t(lang, id ? "nextElement" : "startReview")} →
          </button>
        )}
      </div>
      <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${pct}%` }} /></div>
      {!next && <p className="decision accepted">{t(lang, "allReviewed")}</p>}
    </div>
  );

  if (!id || !result.elements[id]) return <>{header}<p className="note">{t(lang, "pickElement")}</p></>;
  const el = result.elements[id];
  const review = reviews[id];
  const text = Object.fromEntries(result.sentences.map((s) => [s.id, s.text]));
  const name = review?.newName ?? el.name ?? id;

  return (
    <>
      {header}
      <div className="kind">{t(lang, KIND[el.kind])}</div>
      <h3>{name}</h3>
      {el.actor && (
        <div className="note">
          {t(lang, "actor", { actor: el.actor })}
          {el.actor_inferred && <span className="pill amber small">{t(lang, "inferred")}</span>}
        </div>
      )}
      <span className={`pill ${el.sources.length ? "green" : "grey"}`}>
        {el.sources.length ? t(lang, "supported") : t(lang, "noSource")}
      </span>
      {el.sources.length > 0 && (
        <>
          <div className="note"><b>{t(lang, "sourceRef", { refs: el.sources.join(", ") })}</b></div>
          {el.sources.map((s) => (
            <div className="quote" key={s}><span className="k">{s}</span>“{text[s]}”</div>
          ))}
        </>
      )}

      {editing ? (
        <div style={{ marginTop: 18 }}>
          <input className="input" value={draft} autoFocus onChange={(e) => setDraft(e.target.value)} />
          <div className="row">
            <button className="btn btn-primary btn-small" disabled={!draft.trim()}
              onClick={() => { decide({ decision: "edited", newName: draft.trim() }); setEditing(false); }}>
              {t(lang, "save")}
            </button>
            <button className="btn btn-outline btn-small" onClick={() => setEditing(false)}>{t(lang, "cancel")}</button>
          </div>
        </div>
      ) : review ? (
        <>
          <div className={`decision ${review.decision}`}>
            {t(lang, `decided_${review.decision}` as Key, { name: review.newName ?? "" })}
          </div>
          <button className="linkbtn" style={{ marginTop: 12, fontSize: 15 }} onClick={() => setReview(id, null)}>{t(lang, "undo")}</button>
        </>
      ) : (
        <div className="row" style={{ marginTop: 18 }}>
          <button className="btn btn-primary" onClick={() => decide({ decision: "accepted" })}>{t(lang, "accept")}</button>
          <button className="btn btn-outline" onClick={() => { setDraft(name); setEditing(true); }}>{t(lang, "edit")}</button>
          <button className="btn btn-outline red" onClick={() => decide({ decision: "rejected" })}>{t(lang, "reject")}</button>
        </div>
      )}
    </>
  );
}


function Verify({ lang, result, active, onPick }: { lang: Lang; result: Result; active: number | null; onPick: (gid: number) => void }) {
  const { score, results } = result.clarity;
  const cats = categoryScores(results);
  const problems = results.filter(isProblem).length;
  // Problems first; while there are any, start by showing only them.
  const [onlyProblems, setOnlyProblems] = useState(problems > 0);
  const byCategory = groupGuidelines(results, onlyProblems && problems > 0);
  const nameOf = (id: string) => result.elements[id]?.name || id;
  return (
    <>
      <div className="note">{t(lang, "score")}</div>
      <div className="score">
        <span className="big">{score.rounded ?? "–"}</span>
        <span className="note">/ 100</span>
      </div>
      <div className="note">
        {score.value == null ? t(lang, "noScore") : t(lang, "checkedOf", { checked: score.checked, total: score.total, applicable: score.applicable })}
      </div>
      {result.changes.length > 0 && (
        <div className="note">{t(lang, "scoreBefore", { before: result.clarity_before.score.rounded ?? "–", after: score.rounded ?? "–" })}</div>
      )}
      {result.kind === "sop" && (
        <div className="repairs">
          <b>{t(lang, "repairTitle", { n: result.changes.length })}</b>
          {result.changes.length === 0 ? <p className="note">{t(lang, "repairNone")}</p> : (
            <>
              <p className="note">{t(lang, "repairIntro")}</p>
              <ol>{result.changes.map((c, i) => <li key={i}>{lang === "id" ? c.pesan : c.message}</li>)}</ol>
            </>
          )}
        </div>
      )}
      <div className="cats">
        {cats.map((c) => (
          <div className="cat" key={c.category}>
            <span>{t(lang, `cat_${c.category}` as Key)}</span>
            <div className="bar"><span style={{ width: `${c.score}%` }} /></div>
            <span>{c.score}</span>
          </div>
        ))}
      </div>
      <div className="glist-head">
        <span className="note">{problems > 0 ? t(lang, "problemCount", { n: problems }) : t(lang, "noProblems")}</span>
        {problems > 0 && (
          <button className="linkbtn small" onClick={() => setOnlyProblems(!onlyProblems)}>
            {onlyProblems ? t(lang, "showAll", { n: results.length }) : t(lang, "showProblems")}
          </button>
        )}
      </div>
      <p className="note">{t(lang, "clickGuideline")}</p>
      {byCategory.map(([category, rows]) => (
        <div key={category} style={{ marginBottom: 18 }}>
          <div className="kind" style={{ margin: "14px 0 8px" }}>{t(lang, `cat_${category}` as Key).toUpperCase()}</div>
          <div className="glist">
            {rows.map((g) => (
              <div key={g.gid}>
                <button className={`grow s-${g.status}${active === g.gid ? " on" : ""}`} onClick={() => onPick(g.gid)}>
                  <span className="dot" />
                  <span className="gname">
                    ID {g.gid} · {lang === "id" ? g.nama || g.name : g.name}{g.partial && <small> ({t(lang, "partial")})</small>}
                  </span>
                  <span className="gst">{t(lang, `st_${g.status}` as Key)}</span>
                </button>
                {active === g.gid && g.violations.length > 0 && (
                  <div className="gdetail">
                    {g.violations.map((v, i) => (
                      <p key={i}>
                        <b>{nameOf(v.element_id)}</b>: {lang === "id" ? v.pesan || v.message : v.message}<br />
                        {t(lang, "fix", { fix: lang === "id" ? v.saran || v.suggestion : v.suggestion })}
                      </p>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      ))}
    </>
  );
}
