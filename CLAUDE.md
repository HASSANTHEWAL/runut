# Runut + Clarity (team QuantaLabs), ANGEL Innovation Hackathon 2026

## What we are building
Two parts that work together:

1. **Runut (generate):** turns an SOP document (Bahasa Indonesia or English) into a BPMN 2.0 model. Every BPMN element links to its source sentence(s) in the SOP.
2. **Clarity (check):** checks any BPMN 2.0 file against the understandability guidelines of Corradini et al. (2018), highlights violations on the diagram, and gives a score with fix suggestions.

Demo flow: upload SOP → Runut makes the BPMN → Clarity scores it and highlights problems → fixes → score goes up → a consultant approves.

Full spec: `docs/PRD-BPMN-Clarity.md`. It is a 6-month plan. For the hackathon we build only a slice of it.

## About me
- I'm a student learning while I build. Explain important choices in simple English, like to a beginner.
- Before writing code, show me the plan in short steps and wait for my OK.
- After each step, tell me: what you built, which library you used and why, and how I can test it.
- When there are two good options, show both with the trade-off before choosing.

## Rules for the code
- Backend: Python 3.11+, FastAPI later, pytest for tests. Frontend later: React + Vite + TypeScript + bpmn-js.
- Parse BPMN XML safely with defusedxml (block XXE and entity expansion).
- All checks read one internal graph model, never the raw XML.
- Each check is a pure function with two operations: `applies(model)` and `check(model, config)`. It returns a status (respected / violated / needs_review / not_applicable) and a list of violations. Each violation has the element ID, the measured value, the threshold, and a fix suggestion.
- Test first: every check gets one "good" and one "bad" .bpmn fixture before the check is written.
- Same input gives the same output. Thresholds come from config, not hard-coded numbers.
- Any LLM output is JSON validated with Pydantic. Drop any element ID that does not exist in the model.
- For Runut: the LLM returns JSON, and our code converts the JSON to BPMN XML. Never ask the LLM to write BPMN XML directly.
- Labels can be in Bahasa Indonesia or English.
- Keep it simple. No user login, payments or credit system. Our own Anthropic API key goes in .env (Phase 3) and never goes into git.
- Commit to git after each working step with a clear message.
