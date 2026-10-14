# Runut + Clarity

Team QuantaLabs, ANGEL Innovation Hackathon 2026.

- **Runut** turns an SOP (Bahasa Indonesia or English) into a BPMN 2.0 model.
  Every element links back to the SOP sentence it comes from (K1, K2, ...),
  and anything the SOP leaves open is reported as a gap, never invented.
- **Clarity** checks any BPMN 2.0 file against the understandability
  guidelines of Corradini et al. (2018) and gives a score.

## Setup

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
cp .env.example .env   # then fill in your own key; .env is never committed
```

## Use

```bash
# Check a BPMN file
.venv/bin/python -m clarity check model.bpmn

# SOP -> BPMN (.txt, .pdf or .docx), then check it
.venv/bin/python -m runut generate fixtures/sop/reimbursement.txt -o out.bpmn --check
```

Runut saves each AI answer in `.runut-cache/` (not committed), so the same
SOP gives the same BPMN and is only paid for once. Add `--fresh` to ask again.

## Web app

```bash
cd web && npm install && npm run build && cd ..   # once, and after frontend changes
.venv/bin/python -m runut serve                    # http://127.0.0.1:8000
```

Four screens, as in `docs/design/`: upload (or **Coba contoh**: the saved
example, instantly, no AI call) → analysis with live steps → workspace
(diagram, source sentences, Bukti with Terima / Ubah / Tolak, Celah, and
Verifikasi: the Clarity score and guideline list; click a guideline to
highlight its elements) → export (BPMN XML with your edits, JSON report).
Bahasa Indonesia first; English via the toggle.

**Closing gaps.** In the Celah tab, "Buat pertanyaan" turns each open gap
into a multiple-choice question (2–3 options from the AI, plus "Lainnya" with
a text box; nothing is pre-selected). An answer is stored as a new source
sentence J1, J2, … with who and when, and the model is rebuilt from the SOP
plus the answers: new elements cite the J-IDs, the gap shows "Dijawab · J1",
and gap rules, repair and Clarity run again (score before → after). The
answer history is in the JSON report.

For frontend work, run `npm run dev` in `web/` (http://127.0.0.1:5173,
passes `/api` on to the server above).

Safety: the server listens on 127.0.0.1 only and keeps the API key; the
browser never sees it. Uploads: .txt, .pdf, .docx, .bpmn, at most 5 MB.

## Choosing the AI

Set these in `.env`:

| Variable | Values | Default |
|---|---|---|
| `RUNUT_PROVIDER` | `anthropic`, `gemini` or `claude-code` | `anthropic` |
| `RUNUT_MODEL` | a model of that provider | `claude-sonnet-5-5` / `gemini-3.6-flash` / `sonnet` |
| `ANTHROPIC_API_KEY` | your Claude API key | needed for `anthropic` |
| `GEMINI_API_KEY` | your Google AI Studio key | needed for `gemini` |
| `RUNUT_TIMEOUT` | seconds for one AI call | `240` |

All providers answer in the same schema, and the same checks and gap rules
run on every answer. Answers from different providers are cached separately.

### claude-code: your Claude subscription, no API key

**This is the provider we use for testing.** It runs on our Claude Pro
plan, so testing needs no API key and no paid API credits:

```
RUNUT_PROVIDER=claude-code
```

`RUNUT_PROVIDER=claude-code` runs the Claude Code CLI in print mode
(`claude -p --model sonnet --output-format json --json-schema …`) as a
subprocess, so it uses the plan the CLI is logged in with (e.g. Claude Pro).
Install Claude Code and run `claude` once in a terminal to log in. If Runut
says the login expired, run `claude` and `/login` again.

Because an SOP is untrusted text, the CLI runs with no tools and no MCP
servers, in an empty temporary folder, and without API keys in its
environment (an `ANTHROPIC_API_KEY` there would make it bill the API instead
of your plan). Invalid JSON in its answer is a clear error, never a silent
retry. Your plan's usage limits and privacy settings apply.

> **Gemini (free tier) warning**
> Free tier: Google may use this text to improve its products. Use only sample or public SOPs, never confidential ones.

The free tier has request limits. When Gemini says "too many requests",
Runut waits for the delay Google suggests, tries once more, and then stops
with a message saying when to try again.

## Tests

```bash
.venv/bin/python -m pytest -q                 # offline, never calls an API
(cd web && npm test)                          # frontend logic
RUNUT_LIVE=1 .venv/bin/python -m pytest -q -m live   # one real call, with the provider in .env
```
