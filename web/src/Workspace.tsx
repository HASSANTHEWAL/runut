import { useEffect, useMemo, useRef, useState } from "react";
import { Diagram } from "./Diagram";
import { t, type Key, type Lang } from "./i18n";
import { applyEdits, categoryScores, elementsForGap, gapElementIds, reviewProgress } from "./logic";
import type { GuidelineResult, Result, Review } from "./types";

interface Props {
  lang: Lang;
  result: Result;
  reviews: Record<string, Review>;
  setReview: (id: string, review: Review | null) => void;
}

type Tab = "evidence" | "gaps" | "verify";
const KIND: Record<string, Key> = { task: "kindTask", gateway: "kindGateway", event: "kindEvent" };

export function Workspace({ lang, result, reviews, setReview }: Props) {
  const [tab, setTab] = useState<Tab>(result.kind === "bpmn" ? "verify" : "evidence");
  const [selected, setSelected] = useState<string | null>(null);
  const [gapIndex, setGapIndex] = useState<number | null>(null);
  const [gid, setGid] = useState<number | null>(null);

  const xml = useMemo(() => applyEdits(result.bpmn_xml, reviews), [result.bpmn_xml, reviews]);
  const gapIds = useMemo(() => gapElementIds(result), [result]);
  const addedIds = useMemo(() => Object.keys(result.elements).filter((id) => result.elements[id].added), [result]);
  const guideline = result.clarity.results.find((g) => g.gid === gid) ?? null;

  const highlight = useMemo(() => {
    if (tab === "verify" && guideline) {
      return { ids: [...new Set(guideline.violations.map((v) => v.element_id))], cls: `m-${guideline.status}` };
    }
    if (tab === "gaps" && gapIndex != null) {
      return { ids: elementsForGap(result.gaps[gapIndex], result.elements), cls: "m-gap-hit" };
    }
    return { ids: [] as string[], cls: "" };
  }, [tab, guideline, gapIndex, result]);

  const litSentences = useMemo(() => {
    if (tab === "gaps" && gapIndex != null) return new Set(result.gaps[gapIndex].sources);
    if (selected) return new Set(result.elements[selected]?.sources ?? []);
    return new Set<string>();
  }, [tab, gapIndex, selected, result]);

  function select(id: string | null) {
    setSelected(id);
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
            reviews={reviews} onSelect={select} />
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
          <Sources lang={lang} result={result} lit={litSentences} />
        )}
      </div>

      <aside className="card side">
        <nav className="tabs" role="tablist">
          {result.kind === "sop" && (
            <>
              <TabButton on={tab === "evidence"} onClick={() => setTab("evidence")}>{t(lang, "tabEvidence")}</TabButton>
              <TabButton on={tab === "gaps"} onClick={() => setTab("gaps")}>{t(lang, "tabGaps", { n: result.gaps.length })}</TabButton>
            </>
          )}
          <TabButton on={tab === "verify"} onClick={() => setTab("verify")}>{t(lang, "tabVerify")}</TabButton>
        </nav>
        <div className="side-body">
          {tab === "evidence" && (
            <Evidence lang={lang} result={result} id={selected} reviews={reviews} setReview={setReview} />
          )}
          {tab === "gaps" && (
            <Gaps lang={lang} result={result} active={gapIndex} onPick={(i) => setGapIndex(i === gapIndex ? null : i)} />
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

function Sources({ lang, result, lit }: { lang: Lang; result: Result; lit: Set<string> }) {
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
        <span className="hint">{result.filename} · {t(lang, "sourcesMeta", { n: result.sentences.length })}</span>
      </div>
      <div className="sentences" ref={box}>
        {result.sentences.map((s) => (
          <div key={s.id} className={`sentence${lit.has(s.id) ? " on" : ""}`}>
            <span className="k">{s.id}</span>
            <span>{s.text}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

function Evidence({ lang, result, id, reviews, setReview }: {
  lang: Lang; result: Result; id: string | null;
  reviews: Record<string, Review>; setReview: Props["setReview"];
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  useEffect(() => setEditing(false), [id]);
  const progress = reviewProgress(result, reviews);
  const footer = <p className="note" style={{ marginTop: 28 }}>{t(lang, "reviewed", progress)}</p>;

  if (!id || !result.elements[id]) return <><p className="note">{t(lang, "pickElement")}</p>{footer}</>;
  const el = result.elements[id];
  const review = reviews[id];
  const text = Object.fromEntries(result.sentences.map((s) => [s.id, s.text]));
  const name = review?.newName ?? el.name ?? id;

  return (
    <>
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
              onClick={() => { setReview(id, { decision: "edited", newName: draft.trim() }); setEditing(false); }}>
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
          <button className="btn btn-primary" onClick={() => setReview(id, { decision: "accepted" })}>{t(lang, "accept")}</button>
          <button className="btn btn-outline" onClick={() => { setDraft(name); setEditing(true); }}>{t(lang, "edit")}</button>
          <button className="btn btn-outline red" onClick={() => setReview(id, { decision: "rejected" })}>{t(lang, "reject")}</button>
        </div>
      )}
      {footer}
    </>
  );
}

function Gaps({ lang, result, active, onPick }: { lang: Lang; result: Result; active: number | null; onPick: (i: number) => void }) {
  if (result.gaps.length === 0) return <p className="note">{t(lang, "noGaps")}</p>;
  return (
    <>
      <p className="note" style={{ marginTop: 0 }}>{t(lang, "gapsIntro")}</p>
      <p className="note">{t(lang, "gapCounts", {
        ai: result.gaps.filter((g) => g.origin === "ai").length,
        rule: result.gaps.filter((g) => g.origin === "rule").length,
      })}</p>
      {result.gaps.map((g, i) => {
        const names = elementsForGap(g, result.elements).map((id) => result.elements[id].name || id);
        return (
          <button key={i} className={`gapcard${active === i ? " on" : ""}`} onClick={() => onPick(i)}>
            <span className={`origin ${g.origin}`}>
              {g.origin === "ai" ? t(lang, "originAi")
                : `${t(lang, "originRule")}${g.rule ? ` · ${t(lang, `rule_${g.rule}` as Key)}` : ""}`}
            </span>
            <p>{g.description}</p>
            <span className="rel">{t(lang, "related", { names: [...names, ...g.sources].join(" · ") })}</span>
          </button>
        );
      })}
    </>
  );
}

function Verify({ lang, result, active, onPick }: { lang: Lang; result: Result; active: number | null; onPick: (gid: number) => void }) {
  const { score, results } = result.clarity;
  const cats = categoryScores(results);
  const byCategory = new Map<string, GuidelineResult[]>();
  for (const r of results) byCategory.set(r.category, [...(byCategory.get(r.category) ?? []), r]);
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
      <p className="note">{t(lang, "clickGuideline")}</p>
      {[...byCategory].map(([category, rows]) => (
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
