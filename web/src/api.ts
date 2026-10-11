// Talks only to our own server (same origin). The API key never reaches the
// browser: the server holds it and calls the AI itself.
import type { Config, Job, Result } from "./types";

// Every POST carries this header; the server refuses POSTs without it, so a
// page on another site cannot use this app to spend the AI quota.
const GUARD = { "X-Runut-Request": "1" };

async function json<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let message = `HTTP ${r.status}`;
    try {
      const body = await r.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      /* not JSON */
    }
    throw new Error(message);
  }
  return r.json() as Promise<T>;
}

function upload(path: string, file: File, extra: Record<string, string> = {}) {
  const form = new FormData();
  form.append("file", file);
  for (const [k, v] of Object.entries(extra)) form.append(k, v);
  return fetch(path, { method: "POST", headers: GUARD, body: form });
}

export const api = {
  config: () => fetch("/api/config").then((r) => json<Config>(r)),
  check: (file: File) => upload("/api/check", file).then((r) => json<Result>(r)),
  generate: (file: File, fresh: boolean) =>
    upload("/api/generate", file, { fresh: String(fresh) }).then((r) => json<{ job_id: string }>(r)),
  job: (id: string) => fetch(`/api/jobs/${encodeURIComponent(id)}`).then((r) => json<Job>(r)),
  example: () => fetch("/api/example", { method: "POST", headers: GUARD }).then((r) => json<Job>(r)),
};
