import { useEffect, useRef, useState } from "react";
import NavigatedViewer from "bpmn-js/lib/NavigatedViewer";
import "bpmn-js/dist/assets/diagram-js.css";
import "bpmn-js/dist/assets/bpmn-js.css";
import type { Review } from "./types";

interface Props {
  xml: string;
  selected: string | null;
  highlight: { ids: string[]; cls: string };
  gapIds: Set<string>;
  addedIds: string[];
  reviews: Record<string, Review>;
  onSelect: (id: string | null) => void;
  labels: { fit: string; zoomIn: string; zoomOut: string; expand: string; close: string };
}

// Elements a consultant can click: flow nodes, not pools, lanes or arrows.
const CLICKABLE = /Task$|task$|Gateway$|Event$|SubProcess$|CallActivity$/;
const MARKERS = ["m-selected", "m-accepted", "m-rejected", "m-violated", "m-needs_review", "m-respected", "m-gap-hit", "m-added"];

export function Diagram({ xml, selected, highlight, gapIds, addedIds, reviews, onSelect, labels }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const viewer = useRef<NavigatedViewer | null>(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;
  const imported = useRef(0); // bumps after each import, so markers are re-applied

  // Fit the whole diagram into the box.
  const fit = () => {
    const canvas = viewer.current?.get<any>("canvas");
    canvas?.resized(); // the box may have changed size (Perbesar): forget the cached one
    canvas?.zoom("fit-viewport", "auto");
  };
  const step = (delta: number) => viewer.current?.get<any>("zoomScroll").stepZoom(delta);
  // "Perbesar": the diagram fills the window (beside the side panel); Esc closes it.
  const [big, setBig] = useState(false);
  useEffect(() => {
    requestAnimationFrame(() => { if (imported.current > 0) fit(); });
    if (!big) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setBig(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [big]);

  useEffect(() => {
    // Dark canvas (Runut identity): Forest shapes, Sage lines, Fog labels.
    const v = new NavigatedViewer({
      container: host.current!,
      bpmnRenderer: { defaultFillColor: "#123326", defaultStrokeColor: "#9DB8A9", defaultLabelColor: "#E9F5EC" },
    } as any);
    viewer.current = v;
    // If the box had no size when the diagram was first drawn (e.g. while the
    // screen was switching), the zoom came out invalid and nothing showed.
    // Re-fit as soon as the box has a real size and the zoom is not usable.
    const watch = new ResizeObserver(() => {
      const box = host.current?.getBoundingClientRect();
      if (!box || box.width === 0 || box.height === 0 || imported.current === 0) return;
      const { scale } = v.get<any>("canvas").viewbox();
      if (!Number.isFinite(scale) || scale <= 0) fit();
    });
    watch.observe(host.current!);
    v.get<any>("eventBus").on("element.click", (e: any) => {
      const type: string = e.element?.businessObject?.$type ?? "";
      onSelectRef.current(CLICKABLE.test(type) ? e.element.id : null);
    });
    return () => { watch.disconnect(); v.destroy(); };
  }, []);

  useEffect(() => {
    const v = viewer.current;
    if (!v) return;
    const canvas = v.get<any>("canvas");
    const before = imported.current > 0 ? canvas.viewbox() : null;
    // Keep the user's zoom after an edit, but only a usable one.
    const keep = before && Number.isFinite(before.scale) && before.scale > 0 ? before : null;
    v.importXML(xml).then(() => {
      if (keep) canvas.viewbox(keep);
      else canvas.zoom("fit-viewport", "auto");
      imported.current += 1;
      paint();
    }).catch((err: Error) => console.error("BPMN import failed", err));
  }, [xml]);

  function paint() {
    const v = viewer.current;
    if (!v || imported.current === 0) return;
    const canvas = v.get<any>("canvas");
    const registry = v.get<any>("elementRegistry");
    const overlays = v.get<any>("overlays");
    for (const el of registry.getAll()) for (const m of MARKERS) canvas.removeMarker(el, m);
    overlays.remove({ type: "gap" });

    // Flow nodes (tasks, gateways, events) get Mint outlines; pools, lanes and arrows stay Sage.
    for (const el of registry.getAll()) {
      if (el.type === "label") continue; // an event's name: keep it Fog text
      const type: string = el.businessObject?.$type ?? "";
      if (CLICKABLE.test(type)) canvas.addMarker(el, "m-node");
      else if (/Participant$|Lane$/.test(type)) canvas.addMarker(el, "m-lane");
    }
    for (const id of addedIds) if (registry.get(id)) canvas.addMarker(id, "m-added");
    for (const [id, r] of Object.entries(reviews)) {
      if (registry.get(id)) canvas.addMarker(id, r.decision === "rejected" ? "m-rejected" : "m-accepted");
    }
    for (const id of highlight.ids) if (registry.get(id)) canvas.addMarker(id, highlight.cls);
    if (selected && registry.get(selected)) {
      canvas.addMarker(selected, "m-selected");
      // "Elemen berikutnya" may pick one outside the view: scroll just enough to show it.
      canvas.scrollToElement?.(registry.get(selected), 40);
    }
    for (const id of gapIds) {
      if (!registry.get(id)) continue;
      const mark = document.createElement("div");
      mark.className = "gap-mark";
      mark.textContent = "?";
      overlays.add(id, "gap", { position: { top: -10, right: 8 }, html: mark });
    }
  }

  useEffect(paint, [selected, highlight, gapIds, addedIds, reviews]);

  return (
    <div className={`canvas-wrap${big ? " big" : ""}`}>
      <div className="canvas" ref={host} />
      <div className="zoombar" role="toolbar">
        <button onClick={() => step(1)} title={labels.zoomIn} aria-label={labels.zoomIn}>+</button>
        <button onClick={() => step(-1)} title={labels.zoomOut} aria-label={labels.zoomOut}>−</button>
        <button onClick={fit} title={labels.fit}>{labels.fit}</button>
        <button className="expand" onClick={() => setBig(!big)} aria-pressed={big}>
          {big ? labels.close : labels.expand}
        </button>
      </div>
    </div>
  );
}
