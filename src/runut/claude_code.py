"""Provider: the Claude Code CLI in print mode (claude -p), as a subprocess.

It uses the Claude subscription the CLI is logged in with (e.g. Pro), so no
API key is needed. Safety, because an SOP is untrusted text:
- no tools (--tools ""), no MCP servers, no saved session: the model can only
  answer, never act;
- it runs in an empty temporary folder, so it sees no CLAUDE.md or project files;
- API keys are removed from its environment: an ANTHROPIC_API_KEY would make
  the CLI bill the API instead of the subscription, and it needs no other key;
- the SOP goes in through stdin, so it never shows up in the process list.

The answer is validated with the RunutDraft model; invalid JSON is a clear
error, never a silent retry.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile

from pydantic import BaseModel, ValidationError

from runut.answer import DEFAULT_TIMEOUT, Answer, RunutError
from runut.progress import waiting
from runut.schema import RunutDraft

CLI = "claude"
MODEL_ALIASES = ("sonnet", "opus", "haiku")
HIDDEN_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "GEMINI_API_KEY", "GOOGLE_API_KEY")
LOGIN_WORDS = ("authenticate", "login", "log in", "oauth", "credential", "unauthorized")


class CliRunner:
    """Runs the real CLI. Tests pass a fake with the same run() method."""

    def run(self, args, *, input, timeout, cwd, env):
        return subprocess.run(args, input=input, capture_output=True, text=True, timeout=timeout,
                              cwd=cwd, env=env, check=False)


def make_client(*, timeout: float) -> CliRunner:
    if shutil.which(CLI) is None:
        raise RunutError("The Claude Code CLI ('claude') was not found. Install Claude Code, run `claude` "
                         "once in a terminal to log in, then try again.")
    return CliRunner()


def is_model(model: str) -> bool:
    return model in MODEL_ALIASES or model.startswith("claude-")


def _command(model: str, system: str, schema: str) -> list[str]:
    return [CLI, "-p", "--model", model, "--output-format", "json",
            "--system-prompt", system, "--json-schema", schema,
            "--tools", "", "--strict-mcp-config", "--no-session-persistence"]


def _prompt(prompt: str, schema: str) -> str:
    return (f"{prompt}\n\nAnswer with JSON only: one JSON object that matches this JSON Schema, "
            f"with no text before or after it.\n\n{schema}")


def _answer_json(envelope: dict):
    """The structured answer, or the JSON written in the result text."""
    if isinstance(envelope.get("structured_output"), dict):
        return envelope["structured_output"]
    text = (envelope.get("result") or "").strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    try:
        return json.loads(fenced.group(1) if fenced else text)
    except json.JSONDecodeError as exc:
        raise RunutError(f"Claude Code's answer is not valid JSON ({exc.msg} at line {exc.lineno}). "
                         "Nothing was saved; run again to ask once more.") from exc


def ask(client, *, system: str, prompt: str, model: str, timeout: float = DEFAULT_TIMEOUT,
        output: type[BaseModel] = RunutDraft) -> Answer:
    schema = json.dumps(output.model_json_schema(), ensure_ascii=False)
    env = {k: v for k, v in os.environ.items() if k not in HIDDEN_ENV}
    with tempfile.TemporaryDirectory(prefix="runut-cc-") as empty:
        try:
            with waiting("Claude Code", limit=timeout):
                proc = client.run(_command(model, system, schema), input=_prompt(prompt, schema),
                                  timeout=timeout, cwd=empty, env=env)
        except subprocess.TimeoutExpired as exc:
            raise RunutError(f"Claude Code did not answer within {timeout:g} s. Try again, or allow more "
                             "time with RUNUT_TIMEOUT (seconds).") from exc
        except FileNotFoundError as exc:
            raise RunutError("The Claude Code CLI ('claude') was not found.") from exc

    try:
        envelope = json.loads(proc.stdout)
    except json.JSONDecodeError:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise RunutError(f"Claude Code did not return its JSON output (exit code {proc.returncode})"
                         + (f": {detail[0][:200]}" if detail else ".")) from None

    if envelope.get("is_error") or proc.returncode != 0:
        message = str(envelope.get("result") or "unknown error")[:300]
        hint = (" Run `claude` in a terminal and log in (/login), then try again."
                if any(w in message.lower() for w in LOGIN_WORDS) else "")
        raise RunutError(f"Claude Code reported an error: {message}.{hint}")

    try:
        draft = output.model_validate(_answer_json(envelope))
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise RunutError(f"Claude Code's answer did not match the schema: {exc.error_count()} problem(s), "
                         f"first at '{where}' ({first['msg']}).") from exc

    usage = envelope.get("usage") or {}
    return Answer(draft=draft, model=model, request_id=envelope.get("session_id"),
                  input_tokens=usage.get("input_tokens"), output_tokens=usage.get("output_tokens"))
