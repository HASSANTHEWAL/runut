# Build plan: Runut + Clarity (hackathon Prototype Alpha)

Submit target: 17 Oct 2026. Each phase: show the plan first, wait for OK, write tests, keep all tests green, commit when done, and explain what you built in simple English.

Priority if time runs short: Phase 1 > 3 > 4 > 2 > 5 > 6. Never skip tests.

---

## Phase 1: Clarity checking engine (8–10 Oct)
Goal: check a .bpmn file against the most important guidelines from the command line.

1. Python project: `src/clarity`, `tests`, `fixtures`, pytest.
2. Safe parser (defusedxml) → one graph model: elements (id, type, name, documentation, lane, pool), sequence flows (default flows, flow labels), gateways (split/join from in/out counts), diagram shapes (bounds, isMarkerVisible).
3. Check framework (PRD section 4): `applies(model)`, `check(model, config)`, four statuses, violations with element ID, measured value, threshold, suggestion. Score = respected / applicable × 100, needs_review counts 0.5.
4. Checks (rules from PRD tables 4–6), test first with one good + one bad fixture each: ID 2, 8, 12, 13, 16, 17, 18, 19, 20, 21, 22, 34, plus the code-only parts of ID 30 and ID 27 (Indonesian + English word lists). Explain ID 19 before coding it.
5. Command: `python -m clarity check model.bpmn` prints each guideline status, violating element IDs, and the score.

Done when: all tests pass, and a messy diagram from demo.bpmn.io shows the expected violations.

---

## Phase 2: Golden test and more checks (10 Oct)
Goal: prove the engine agrees with the published paper.

1. Add checks (PRD tables 4–8): ID 10, 11, 14, 15, 24, 32, 50, and the code-only part of ID 26.
2. Read `docs/understandable_bpmn.pdf` (Corradini et al.), find the "Manage Amendment" case (model before and after redesign). Rebuild both as fixtures with diagram shapes: `fixtures/golden/manage_amendment_before.bpmn` and `..._after.bpmn`.
3. Golden test (for the IDs we have implemented):
   - Before: violated or needs_review for 10, 14, 17, 22, 24, 32; candidates 26, 27, 50.
   - After: respected for 10, 17, 22, 24, 27, 32, 50; needs_review for 14; still violated for 19.
   List any ID we have not implemented as "not implemented yet", never as passed.
4. Run on 3–5 diagrams made in demo.bpmn.io and save the output to `docs/results.md`.

Done when: the golden test passes and results.md has real output.

---

## Phase 3: Runut generator, SOP to BPMN (11–12 Oct)
Goal: turn an SOP into BPMN where every element links to its source sentence, then check it with Clarity.

1. Input .txt, .pdf (pdfplumber) or .docx (python-docx). Split into numbered sentences K1, K2, ... (handle Indonesian abbreviations like "dll.", "No.", "Bpk.").
2. LLM call with the Anthropic Python SDK. API key from `.env` (never commit it; add `.env` to .gitignore). Model name from an env variable. Temperature 0.
3. The LLM returns JSON only, validated with Pydantic, retry once if invalid:
   actors[], tasks[{id, name, actor, source_sentences[]}], gateways[{id, question, source_sentences[]}], events[{id, type, name, source_sentences[]}], flows[{from, to, label, is_default}], gaps[{description, source_sentences[]}].
   Rules for the LLM: task names are verb + object in the SOP's language (e.g. "Verifikasi Dokumen"); gateway questions end with "?"; every exclusive split labels its outgoing flows and has a default flow; one start event; every path ends in an end event. If the SOP does not say what happens on a path (e.g. rejection), do NOT invent it: add it to gaps with the source sentence.
4. Our code (not the LLM) converts the JSON to BPMN 2.0 XML: one lane per actor, source sentence IDs stored in each element's documentation, and a simple left-to-right layout with diagram shapes so it renders and appearance checks work.
5. Run Clarity on the result. Command: `python -m runut generate sop.pdf -o out.bpmn --check`
6. Tests: schema validation, JSON-to-XML gives XML that Clarity parses, sample fixture `fixtures/sop/reimbursement.txt`.

Done when: the sample SOP produces a BPMN that opens in demo.bpmn.io, every element has source sentences, and Clarity prints a score.

---

## Phase 4: Web app (12–14 Oct)
Goal: the demo screens.

1. FastAPI: `POST /api/check` (BPMN file → results), `POST /api/generate` (SOP → BPMN XML, sources, gaps, results).
2. React + Vite + TypeScript + bpmn-js viewer:
   - Upload an SOP or a BPMN file.
   - Diagram with violating elements highlighted (markers/overlays).
   - Guideline list with status colours: green respected, red violated, yellow needs review, grey not applicable. Score, plus score per category.
   - Click a guideline → highlight its elements. Click an element → its violations and, for Runut output, its source sentences highlighted in the SOP text panel.
   - Gaps panel. Download BPMN XML and a JSON report.
   - Language toggle: Bahasa Indonesia (default) and English.
3. Follow the four screens of the Runut design: upload → analysis → workspace → export.

Done when: the full flow works in the browser from SOP to highlighted diagram.

---

## Phase 5: AI review and repair loop (14–15 Oct)
Goal: AI checks for labels, and automatic fixes that raise the score.

1. AI checks (LLM, temperature 0, JSON output, drop any element ID that does not exist): semantic parts of ID 30 (verb + object, Indonesian and English) and ID 27. Mark their source as "AI".
2. Repair loop for Runut output, only for safe fixes: add "?" to gateway questions, add a missing end event, remove a 1-in-1-out gateway, insert a gateway for an implicit split, choose a default flow when the SOP names the "otherwise" path. Re-generate, re-check, and show score before → after with a change log.
3. Never invent business logic. If a fix needs information the SOP does not have, add it to gaps instead.
4. Gap rules: deterministic checks that run after the AI and add gaps it missed. Test first: one fixture per rule that must fire, one that must not.
   - **Check step without a decision.** A task whose verb (the first word of its name, e.g. "Memverifikasi", "Periksa") is a check verb (memeriksa, memverifikasi, menilai, cek, validasi, verify, check, and their base forms) and that is not followed directly by a decision (an exclusive split with a question) → gap "Apa yang terjadi jika pemeriksaan gagal?". The task's verb, not the whole sentence, because one sentence can hold two tasks ("… dan …") and "nilai" is also a noun. Example from the sample SOP: K8 (Bagian Keuangan memverifikasi bukti pembayaran).
   - **Deadline without a late path.** A source sentence with a deadline phrase (paling lambat, maksimal … hari, within … days) and no path for being late (no decision that cites the sentence or asks about lateness) → gap "Apa yang terjadi jika terlambat?". Example: K2 (paling lambat 7 hari).
   - **Actor not named in the source.** A task whose actor name does not appear in any of its source sentences → mark the actor "disimpulkan, perlu konfirmasi" (inferred, needs confirmation). Example: K7 (Klaim yang disetujui diteruskan kepada Bagian Keuangan: who forwards it is not said). Also listed in the gaps, so it is on the export checklist.
   Every gap shows where it came from: "AI" or "aturan" (a rule). A rule does not add a gap the AI already reported for the same sentence. Word lists live in config, Indonesian and English. Measured on the sample SOP: Gemini found only the planted gap (K6) and missed the K8 and K2 gaps.

Done when: the repair loop raises the score on fixtures with planted problems, with a change log (on the sample SOP the AI's structure needed no safe fix: its remaining findings are ID 14 needs-review, the ID 19 trade-off and an ID 27 label, none safe to change automatically), and the gap rules add the K8 and K2 gaps and flag the K7 actor.

---

## Phase 6: Evidence and demo (15–16 Oct)
1. Run on 3–5 SOPs (the sample plus real public Indonesian SOPs). Save a table to `docs/results.md`: elements found, violations before and after repair, score before and after, processing time.
   - Run each SOP 3 times (`--fresh`) and report how often each gap appears (e.g. "K8: 1 of 3 runs by the AI, 3 of 3 with the rules"). The same SOP gave 1 gap on one run and 2 on another, so a single run is not evidence.
2. Write a 2–3 minute demo script: problem, upload SOP, BPMN with sources, Clarity violations, repair, score up, export.
3. Fix anything that breaks during a full run-through.
