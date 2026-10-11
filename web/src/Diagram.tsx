import { useEffect, useRef } from "react";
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
}

// Elements a consultant can click: flow nodes, not pools, lanes or arrows.
const CLICKABLE = /Task$|task$|Gateway$|Event$|SubProcess$|CallActivity$/;
const MARKERS = ["m-selected", "m-accepted", "m-rejected", "m-violated", "m-needs_review", "m-respected", "m-gap-hit", "m-added"];

export function Diagram({ xml, selected, highlight, gapIds, addedIds, reviews, onSelect }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const viewer = useRef<NavigatedViewer | null>(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;
  const imported = useRef(0); // bumps after each import, so markers are re-applied

  useEffect(() => {
    const v = new NavigatedViewer({ container: host.current! });
    viewer.current = v;
    v.get<any>("eventBus").on("element.click", (e: any) => {
      const type: string = e.element?.businessObject?.$type ?? "";
      onSelectRef.current(CLICKABLE.test(type) ? e.element.id : null);
    });
    return () => v.destroy();
  }, []);

  useEffect(() => {
    const v = viewer.current;
    if (!v) return;
    const canvas = v.get<any>("canvas");
    const keep = imported.current > 0 ? canvas.viewbox() : null;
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

    for (const id of addedIds) if (registry.get(id)) canvas.addMarker(id, "m-added");
    for (const [id, r] of Object.entries(reviews)) {
      if (registry.get(id)) canvas.addMarker(id, r.decision === "rejected" ? "m-rejected" : "m-accepted");
    }
    for (const id of highlight.ids) if (registry.get(id)) canvas.addMarker(id, highlight.cls);
    if (selected && registry.get(selected)) canvas.addMarker(selected, "m-selected");
    for (const id of gapIds) {
      if (!registry.get(id)) continue;
      const mark = document.createElement("div");
      mark.className = "gap-mark";
      mark.textContent = "!";
      overlays.add(id, "gap", { position: { top: -10, right: 8 }, html: mark });
    }
  }

  useEffect(paint, [selected, highlight, gapIds, addedIds, reviews]);

  return <div className="canvas" ref={host} />;
}
