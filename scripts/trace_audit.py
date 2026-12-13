#!/usr/bin/env python3
"""Free trace audit: turn the text of a GitHub issue into an agentest report (markdown).

Used by .github/workflows/trace-audit.yml. The issue text is untrusted, so this script treats it as data only:

* it reads the issue from the event payload file (never from a shell string);
* it parses JSON and nothing else (no eval, no YAML, no templates, no imports from the input);
* it caps the size of what it reads, how many traces it accepts and how long agentest may run;
* it runs agentest in a child process with a timeout, a scratch directory and a small environment (no tokens);
* every value that comes from the input is shown inside a code span, so it cannot add links, images or mentions.

No LLM is called and nothing is sent anywhere except one optional download of a file attached to the issue
(https only, from github.com attachment URLs).

Usage: python scripts/trace_audit.py --event "$GITHUB_EVENT_PATH" --out report.md
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

MARKER = "<!-- agentest-trace-audit -->"
REPO_URL = "https://github.com/srpadmanabhuni/agentest"
DOCS_URL = "https://srpadmanabhuni.github.io/agentest/trace-audit.html"
TEST_DOC = REPO_URL + "/blob/main/docs/tests/{id}.md"

MAX_PASTED_CHARS = 120_000  # an issue body is at most 65,536 characters on GitHub; anything longer is refused
MAX_ATTACHMENT_BYTES = 2_000_000
MAX_TRACES = 50
RUN_TIMEOUT_S = 90
MAX_COMMENT_CHARS = 60_000  # GitHub allows 65,536
ATTACHMENT_RE = re.compile(r"https://github\.com/user-attachments/files/\d+/[A-Za-z0-9._-]{1,120}\.(?:json|jsonl|txt|log)")
ATTACHMENT_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")
LABELS = ("Trace format", "Trace", "Privacy")
ID_RE = re.compile(r"^[A-Z][A-Z0-9]{0,2}-[0-9]{3}$")
STATUS_ORDER = ("fail", "pass", "n/a")

# Native-log dialects that are plain data mappings. "file:my.py" runs code, so it is never accepted here.
NATIVE_DIALECTS = ("steps", "events", "openai_agents", "langgraph_msgs", "autogen", "smolagents", "n8n")


class AuditError(Exception):
    """The input cannot be audited. The message is safe to show: it is written here, never copied from the input."""


# --- reading the issue -------------------------------------------------------------------------------------------

def parse_form(body: str) -> dict[str, str]:
    """Split an issue-form body into {label: text}. Only the known labels start a section, so a "###" line inside a
    pasted trace stays part of the trace."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in (body or "").replace("\r\n", "\n").split("\n"):
        m = re.fullmatch(r"###\s+(.+?)\s*", line)
        if m and m.group(1) in LABELS and m.group(1) not in sections:
            current = m.group(1)
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    out = {k: "\n".join(v).strip() for k, v in sections.items()}
    return {k: ("" if v == "_No response_" else v) for k, v in out.items()}


def choose_format(value: str) -> str:
    """"otlp" or a native dialect name, from the dropdown text. Anything unknown falls back to OTLP."""
    m = re.search(r"dialect:\s*([a-z_0-9]+)", value or "")
    if m and m.group(1) in NATIVE_DIALECTS:
        return m.group(1)
    return "otlp"


def strip_fence(text: str) -> str:
    """A pasted block may sit inside a Markdown code fence (GitHub adds one when a field renders as code)."""
    t = text.strip()
    if t.startswith(("{", "[")):
        return t
    m = re.search(r"(?m)^[ \t]*(\x60{3,}|~{3,})[^\n]*\n(.*?)\n[ \t]*\1[ \t]*$", t, re.S)
    return m.group(2).strip() if m else t


def attachment_url(text: str) -> str | None:
    """The one attachment link of a field that holds a link instead of JSON, or None."""
    t = strip_fence(text)
    if len(t) > 500:  # a pasted trace is long; a field that only links to an attached file is short
        return None
    urls = ATTACHMENT_RE.findall(t)
    return urls[0] if len(set(urls)) == 1 else None


class _HostCheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        if parts.scheme != "https" or parts.hostname not in ATTACHMENT_HOSTS:
            raise urllib.error.URLError("redirect to a host that is not allowed")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_attachment(url: str) -> str:
    """Download one attached file (size-capped, https only, allow-listed hosts). Returns text."""
    if not ATTACHMENT_RE.fullmatch(url):
        raise AuditError("The attached file link is not a GitHub issue attachment.")
    opener = urllib.request.build_opener(_HostCheckedRedirects)
    try:
        with opener.open(urllib.request.Request(url, headers={"User-Agent": "agentest-trace-audit"}), timeout=20) as r:
            data = r.read(MAX_ATTACHMENT_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AuditError("The attached file could not be downloaded. Paste the trace into the form instead.") from None
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise AuditError(f"The attached file is larger than {MAX_ATTACHMENT_BYTES // 1_000_000} MB. Audit a smaller trace, or run agentest locally (see below).")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AuditError("The attached file is not UTF-8 text.") from None


def get_trace_text(fields: dict[str, str], fetch: Callable[[str], str] = fetch_attachment) -> str:
    raw = fields.get("Trace", "")
    if not raw.strip():
        raise AuditError("The Trace field is empty. Paste the trace JSON, or drag a .json or .txt file into the box.")
    if len(raw) > MAX_PASTED_CHARS:
        raise AuditError("The pasted text is too large for an issue. Attach it as a file, or run agentest locally (see below).")
    url = attachment_url(raw)
    if url:
        return fetch(url)
    return strip_fence(raw)


# --- parsing -----------------------------------------------------------------------------------------------------

def _loads(text: str):
    try:
        return json.loads(text)
    except RecursionError:
        raise AuditError("The JSON is nested too deeply to read.") from None


def parse_documents(text: str) -> list[dict]:
    """JSON text -> a list of JSON objects. Accepts one object, an array of objects, or JSON Lines (one object per line)."""
    t = text.lstrip("\ufeff").strip()
    if not t:
        raise AuditError("The trace is empty.")
    docs: list = []
    try:
        whole = _loads(t)
        docs = whole if isinstance(whole, list) else [whole]
    except ValueError:
        lines = [(n, ln) for n, ln in enumerate(t.splitlines(), 1) if ln.strip()]
        if len(lines) < 2:
            raise AuditError("The text is not valid JSON. Paste the whole trace file, unchanged; no comments or trailing text.") from None
        for n, ln in lines:
            try:
                docs.append(_loads(ln))
            except ValueError:
                raise AuditError(f"The text is neither one JSON document nor JSON Lines: line {n} is not valid JSON.") from None
    if not docs:
        raise AuditError("The trace holds no JSON objects.")
    if len(docs) > MAX_TRACES:
        raise AuditError(f"The input holds more than {MAX_TRACES} traces. Audit a few at a time, or run agentest locally (see below).")
    if any(not isinstance(d, dict) for d in docs):
        raise AuditError("Every item must be a JSON object.")
    return docs


def check_shape(docs: list[dict], fmt: str) -> None:
    if fmt == "otlp":
        if any(not isinstance(d.get("resourceSpans"), list) for d in docs):
            raise AuditError(
                "This is JSON, but not an OTLP trace export: each document needs a top-level resourceSpans list. "
                "If it is a log from your framework, pick a native-log format in the form instead."
            )
    elif any(not isinstance(d.get("trace", []), list) for d in docs):
        raise AuditError("Each native-log record needs a trace list (see the dialect in the docs).")


# --- running agentest --------------------------------------------------------------------------------------------

def _child_env() -> dict[str, str]:
    keep = ("PATH", "HOME", "LANG", "LC_ALL", "SYSTEMROOT", "TEMP", "TMP")
    env = {k: v for k, v in os.environ.items() if k in keep}
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8", NO_COLOR="1")
    return env


def _agentest(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([sys.executable, "-m", "agentest", "std", *args], cwd=cwd, env=_child_env(), capture_output=True, text=True, timeout=RUN_TIMEOUT_S, check=False)
    except subprocess.TimeoutExpired:
        raise AuditError(f"agentest did not finish within {RUN_TIMEOUT_S} seconds, so the audit was stopped. Try a smaller trace, or run agentest locally (see below).") from None


def _agentest_message(p: subprocess.CompletedProcess) -> str:
    line = next((ln.strip() for ln in (p.stdout + "\n" + p.stderr).splitlines() if ln.strip()), "")
    return line[:300]


def native_map(dialect: str) -> dict:
    """The import mapping for a built-in dialect: where the final reply sits in a record (`output.final`)."""
    if dialect not in NATIVE_DIALECTS:
        raise AuditError("Unknown native-log dialect.")
    return {"dialect": dialect, "observations": {"final_answer": ["output.final"]}}


def run_agentest(docs: list[dict], fmt: str, workdir: Path) -> dict:
    """Run agentest on the parsed documents; return its agentest.verdicts/1 document."""
    src = workdir / ("trace.otlp.jsonl" if fmt == "otlp" else "native.jsonl")
    src.write_text("".join(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n" for d in docs), encoding="utf-8")
    trace = src
    if fmt != "otlp":
        trace = workdir / "trace.otlp.jsonl"
        (workdir / "map.json").write_text(json.dumps(native_map(fmt)), encoding="utf-8")  # written here from the allow-list, never from the input
        p = _agentest(["import", src.name, "--map", "map.json", "--out", trace.name], workdir)
        if p.returncode != 0 or not trace.exists():
            raise AuditError(f"The native log could not be converted with the {fmt} dialect.") from _Detail(_agentest_message(p))
    out = workdir / "verdicts.json"
    p = _agentest(["run", "--otlp", trace.name, "--format", "json", "--out", out.name], workdir)
    if p.returncode != 0 or not out.exists():
        raise AuditError("agentest could not read this trace.") from _Detail(_agentest_message(p))
    try:
        doc = json.loads(out.read_text(encoding="utf-8"))
    except ValueError:
        raise AuditError("agentest did not produce a readable report.") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("results"), list):
        raise AuditError("agentest did not produce a readable report.")
    return doc


class _Detail(Exception):
    """Carries agentest's own one-line message (it may echo input text, so it is shown in a code span)."""


# --- rendering ---------------------------------------------------------------------------------------------------

def code(text: object, limit: int = 220) -> str:
    """Text from the input or from agentest, as an inline code span: no links, images, HTML or mentions, one line."""
    s = re.sub(r"\s+", " ", str(text)).replace("\x60", "'").replace("|", "/").strip()
    s = s[:limit] + ("..." if len(s) > limit else "")
    return "\x60" + s + "\x60" if s else "-"


def _link(tid: str) -> str:
    return f"[{tid}]({TEST_DOC.format(id=tid)})"


def _clean(results: list) -> list[dict]:
    rows = []
    for r in results:
        if isinstance(r, dict) and isinstance(r.get("id"), str) and ID_RE.match(r["id"]) and r.get("status") in STATUS_ORDER:
            rows.append(r)
    return sorted(rows, key=lambda r: r["id"])


def footer(fmt: str) -> str:
    if fmt == "otlp":
        cmd = "agentest std run --otlp trace.json --format md"
        save = "Save your trace as \x60trace.json\x60, then:"
    else:
        cmd = "agentest std import log.jsonl --map map.json --out trace.otlp.jsonl\nagentest std run --otlp trace.otlp.jsonl --format md"
        save = f"Save your log as \x60log.jsonl\x60 and the line \x60{json.dumps(native_map(fmt))}\x60 as \x60map.json\x60, then:"
    return "\n".join([
        "### Run this locally",
        "",
        save,
        "",
        "\x60\x60\x60bash",
        "pip install agentest-ai",
        cmd,
        "\x60\x60\x60",
        "",
        "Add \x60--card agent-card.json --tools tools.json\x60 to give agentest your tool list and policy; many checks stay n/a without them. "
        f"[How this audit works]({DOCS_URL}) · [Reading the report]({REPO_URL}/blob/main/docs/READING-THE-REPORT.md) · "
        f"[Repository]({REPO_URL})",
        "",
        "<sub>This audit is offline and rule-based: no LLM, no scoring by a model. The trace you posted is public in this issue; "
        "if it holds anything sensitive, edit it out of the issue body now (edits re-run the audit). It ran with agentest {version} from the repository's main branch, "
        "so details can differ slightly from the PyPI release.</sub>",
    ])


def render_report(doc: dict, fmt: str, n_traces: int) -> str:
    rows = _clean(doc["results"])
    by: dict[str, list[dict]] = {s: [r for r in rows if r["status"] == s] for s in STATUS_ORDER}
    version = str(doc.get("tool", {}).get("version", "")) if isinstance(doc.get("tool"), dict) else ""
    version = version if re.fullmatch(r"[0-9A-Za-z.+-]{1,20}", version) else "unknown"
    lines = [MARKER, "## agentest trace audit", ""]
    noun = "trace" if n_traces == 1 else "traces"
    lines.append(f"Judged {n_traces} {noun} from this issue offline, with deterministic rules and no LLM. "
                 f"**{len(by['fail'])} failed, {len(by['pass'])} passed, {len(by['n/a'])} n/a.**")
    lines.append("")
    if not by["fail"] and not by["pass"]:
        lines += ["Nothing could be judged: every check was n/a, which means the trace has no signal for any of them. "
                  "Check that the spans carry \x60gen_ai.operation.name\x60 (see the [trace format]("
                  f"{REPO_URL}/blob/main/docs/TRACE-FORMAT.md)).", ""]
    if by["fail"]:
        lines += ["### Failed", "", "| Check | What it checks | Evidence from your trace |", "|---|---|---|"]
        for r in by["fail"]:
            lines.append(f"| {_link(r['id'])} | {code(r.get('title', ''), 120)} | {code(r.get('detail', ''))} |")
        lines.append("")
    elif by["pass"]:
        lines += ["### Failed", "", "No check failed on this trace.", ""]
    if by["pass"]:
        lines += [f"<details><summary>Passed ({len(by['pass'])})</summary>", ""]
        lines += [f"- {_link(r['id'])} {code(r['title'], 120)}" if r.get("title") else f"- {_link(r['id'])}" for r in by["pass"]]
        lines += ["", "</details>", ""]
    if by["n/a"]:
        groups: dict[str, list[str]] = {}
        for r in by["n/a"]:
            groups.setdefault(str(r.get("detail", "")), []).append(r["id"])
        lines += [f"<details><summary>n/a ({len(by['n/a'])}): no evidence in the trace, which is not a pass</summary>", ""]
        for reason, ids in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            reason = reason.removeprefix("no standard signal: ")
            lines.append(f"- {code(reason, 200)}: " + ", ".join(_link(i) for i in ids))
        lines += ["", "</details>", ""]
    lines.append(footer(fmt).replace("{version}", version))
    text = "\n".join(lines)
    if len(text) > MAX_COMMENT_CHARS:
        keep = text.index("### Run this locally")
        tail = text[keep:]
        text = text[: MAX_COMMENT_CHARS - len(tail) - 200].rsplit("\n", 1)[0] + "\n\n_The report was shortened to fit a comment; run it locally for the full list._\n\n" + tail
    return text


def render_error(message: str, detail: str = "") -> str:
    lines = [MARKER, "## agentest trace audit", "", "I could not audit this trace.", "", f"**Why:** {message}"]
    if detail:
        lines += ["", f"agentest said: {code(detail, 300)}"]
    lines += [
        "",
        "**What works:**",
        "",
        "- An OpenTelemetry OTLP/JSON trace export (one document, or one per line), with GenAI spans (\x60gen_ai.operation.name\x60).",
        "- Or a native log in one of the built-in dialects, chosen in the form.",
        "",
        f"Fix the text in the issue body (editing it re-runs the audit), or see [Free agent trace audit]({DOCS_URL}) for the accepted shapes and a bundled sample you can copy. "
        "You can also run agentest on your machine, where nothing is posted publicly:",
        "",
        "\x60\x60\x60bash",
        "pip install agentest-ai",
        "agentest std run --otlp trace.json --format md",
        "\x60\x60\x60",
        "",
        "<sub>The trace you posted is public in this issue. Redact secrets and personal data before sharing.</sub>",
    ]
    return "\n".join(lines)


# --- entry points ------------------------------------------------------------------------------------------------

def audit_body(body: str, fetch: Callable[[str], str] = fetch_attachment) -> str:
    """The comment text for one issue body. Never raises: any failure becomes a helpful error comment."""
    try:
        fields = parse_form(body)
        if "Trace" not in fields:
            raise AuditError("The issue body does not look like the trace-audit form. Open a new issue from the \"Audit my agent trace\" form.")
        fmt = choose_format(fields.get("Trace format", ""))
        docs = parse_documents(get_trace_text(fields, fetch))
        check_shape(docs, fmt)
        with tempfile.TemporaryDirectory(prefix="trace-audit-") as d:
            verdicts = run_agentest(docs, fmt, Path(d))
        return render_report(verdicts, fmt, len(docs))
    except AuditError as e:
        cause = e.__cause__
        return render_error(str(e), str(cause) if isinstance(cause, _Detail) else "")
    except Exception:  # noqa: BLE001 - the audit must always answer; the details stay in the job log
        import traceback

        traceback.print_exc()
        return render_error("Something unexpected went wrong while reading the trace. A maintainer will take a look.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--event", required=True, help="path to the GitHub event payload (JSON)")
    ap.add_argument("--out", required=True, help="where to write the comment (Markdown)")
    args = ap.parse_args(argv)
    event = json.loads(Path(args.event).read_text(encoding="utf-8"))
    issue = event.get("issue") or {}
    body = issue.get("body") if isinstance(issue.get("body"), str) else ""
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)  # the workflow writes to report/report.md, and report/ does not exist yet
    out.write_text(audit_body(body) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
