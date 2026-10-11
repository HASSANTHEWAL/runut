// Shapes returned by the FastAPI server (src/runut/web.py).

export type Status = "respected" | "violated" | "needs_review" | "not_applicable";

export interface Violation {
  element_id: string;
  message: string;
  measured: string | number | null;
  threshold: string | number | null;
  suggestion: string;
  pesan: string; // message in Bahasa Indonesia
  saran: string; // suggestion in Bahasa Indonesia
}

export interface GuidelineResult {
  gid: number;
  name: string;
  nama: string; // Bahasa Indonesia
  category: string;
  status: Status;
  partial: boolean;
  violations: Violation[];
}

export interface Score {
  value: number | null;
  rounded: number | null; // shown as-is: half points round up, same as the CLI
  checked: number;
  applicable: number;
  total: number;
  summary: string;
}

export interface ElementInfo {
  kind: "task" | "gateway" | "event";
  name: string | null;
  actor: string | null;
  actor_inferred: boolean; // the SOP does not name who does it: "disimpulkan, perlu konfirmasi"
  added: boolean; // drawn by the repair loop, not by the AI
  sources: string[];
}

export interface Gap {
  description: string;
  sources: string[];
  origin: "ai" | "rule"; // who found it: the AI, or one of our gap rules
  rule: string | null;
}

export interface Result {
  kind: "sop" | "bpmn";
  filename: string;
  process_name: string | null;
  used: "example" | "cache" | "ai" | null;
  provider: string | null;
  model: string | null;
  sentences: { id: string; text: string }[];
  elements: Record<string, ElementInfo>;
  gaps: Gap[];
  dropped: string[];
  bpmn_xml: string;
  clarity: { score: Score; results: GuidelineResult[] };
  clarity_before: { score: Score; results: GuidelineResult[] }; // before the repair loop
  changes: Change[]; // the repair loop's change log
}

export interface Change {
  fix: string;
  element_id: string;
  pesan: string; // Bahasa Indonesia
  message: string; // English
}

export type StepKey = "read" | "ai" | "check" | "draw" | "repair";

export interface JobStep {
  key: StepKey;
  state: "waiting" | "running" | "done" | "failed";
  seconds: number | null;
  detail: Record<string, unknown>;
}

export interface Job {
  id: string;
  state: "running" | "done" | "error";
  error: string | null;
  result: Result | null;
  steps: JobStep[];
}

export interface Config {
  provider: string | null;
  model: string | null;
  warning: string | null;
  error: string | null;
  max_upload_mb: number;
  accept: string[];
}

export type Decision = "accepted" | "edited" | "rejected";

export interface Review {
  decision: Decision;
  newName?: string;
}
