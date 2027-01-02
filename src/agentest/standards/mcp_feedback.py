"""Opt-in, local-only feedback notes for the agentest MCP server.

Off by default. When the user turns it on (`agentest mcp --feedback` or AGENTEST_MCP_FEEDBACK=1), a coding agent can
leave a short note when a check was wrong, unclear or missing. The note is one JSON line appended to a file on the
user's own machine (default: .agentest/feedback.jsonl in the project). Nothing is sent anywhere: this module uses the
standard library only and opens no network connection. `agentest feedback summary` reads the file back.

Notes never change a check or a verdict.
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = "agentest.feedback/1"
ENV_ENABLE = "AGENTEST_MCP_FEEDBACK"
ENV_FILE = "AGENTEST_FEEDBACK_FILE"
DEFAULT_FILE = Path(".agentest") / "feedback.jsonl"
KINDS = ("false_alarm", "missed_failure", "unclear_message", "missing_check", "other")
MAX_TEXT = 2000
MAX_REF = 300
MAX_FILE_BYTES = 1_000_000  # a runaway agent cannot fill the disk; past this the tool says so instead of writing
ID_RE = re.compile(r"^[A-Z][A-Z0-9]{0,2}-[0-9]{3}$")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TRUE = {"1", "true", "yes", "on"}


class FeedbackError(ValueError):
    """A note that cannot be saved. The message is safe to show to the agent."""


def enabled_by_env(env: dict[str, str] | None = None) -> bool:
    return (env if env is not None else os.environ).get(ENV_ENABLE, "").strip().lower() in _TRUE


def feedback_path(explicit: str | os.PathLike | None = None, env: dict[str, str] | None = None) -> Path:
    """The file notes go to: --feedback-file, else AGENTEST_FEEDBACK_FILE, else ./.agentest/feedback.jsonl.

    Only the person who starts the server chooses this path; the agent's tool call cannot change it."""
    chosen = explicit or (env if env is not None else os.environ).get(ENV_FILE, "").strip()
    return Path(chosen).expanduser() if chosen else Path.cwd() / DEFAULT_FILE


def _clean(text: object, limit: int) -> str:
    s = _CONTROL.sub("", str(text if text is not None else "")).strip()
    return s[:limit]


def make_record(kind: str, text: str, check_id: str = "", trace_ref: str = "", version: str = "") -> dict:
    """Validate the agent's note and build the JSON record. Raises FeedbackError with a reason the agent can act on."""
    k = (kind or "").strip().lower().replace("-", "_").replace(" ", "_")
    if k not in KINDS:
        raise FeedbackError(f"kind must be one of: {', '.join(KINDS)}.")
    body = _clean(text, MAX_TEXT)
    if not body:
        raise FeedbackError("text is empty. In one or two sentences, say what was wrong, unclear or missing.")
    cid = (check_id or "").strip().upper()
    if cid and not ID_RE.match(cid):
        raise FeedbackError("check_id must look like T1-018 (or leave it empty).")
    rec = {
        "schema": SCHEMA,
        "time": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "agentest_version": version,
        "kind": k,
        "check_id": cid or None,
        "text": body,
        "trace_ref": _clean(trace_ref, MAX_REF) or None,
    }
    return rec


def append_record(rec: dict, path: Path) -> Path:
    """Append one JSON line to a local file, creating its folder if needed."""
    line = json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"
    if path.is_dir():
        raise FeedbackError("The feedback file path is a folder, not a file.")
    if path.exists() and path.stat().st_size + len(line.encode("utf-8")) > MAX_FILE_BYTES:
        raise FeedbackError(f"The local feedback file is full ({MAX_FILE_BYTES // 1000} KB). "
                            "Ask the user to read it with 'agentest feedback summary' and move or clear it.")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(line)
    except OSError as e:
        raise FeedbackError(f"The feedback note could not be saved to the local file: {e.strerror or 'file error'}.") from None
    return path


def read_records(path: Path) -> tuple[list[dict], int]:
    """(records, skipped): well-formed notes in file order, and how many lines were not one."""
    rows: list[dict] = []
    skipped = 0
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not ln.strip():
            continue
        try:
            d = json.loads(ln)
        except (ValueError, RecursionError):
            skipped += 1
            continue
        if (
            isinstance(d, dict)
            and d.get("kind") in KINDS
            and isinstance(d.get("text"), str)
            and (d.get("check_id") is None or isinstance(d["check_id"], str))
        ):
            rows.append(d)
        else:
            skipped += 1
    return rows, skipped


def _snip(text: str, limit: int = 200) -> str:
    s = re.sub(r"\s+", " ", text).strip()
    return s[:limit] + ("..." if len(s) > limit else "")


def summarize(rows: list[dict], skipped: int = 0, latest: int = 5, markdown: bool = False) -> str:
    """Counts by kind and by check, then the latest notes. With markdown=True the text is ready to review and paste."""
    kinds = Counter(r["kind"] for r in rows)
    checks = Counter(r["check_id"] for r in rows if r.get("check_id"))
    times = sorted(str(r["time"]) for r in rows if r.get("time"))
    h = "## " if markdown else ""
    out = [f"{h}agentest feedback notes: {len(rows)}"]
    if times:
        out.append(f"From {times[0]} to {times[-1]} (UTC)")
    if skipped:
        out.append(f"{skipped} line(s) in the file were not valid notes and were skipped.")
    out += ["", f"{h}By kind"]
    out += [f"- {k}: {kinds[k]}" for k in KINDS if kinds[k]]
    if checks:
        out += ["", f"{h}By check"]
        out += [f"- {cid}: {n}" for cid, n in sorted(checks.items(), key=lambda kv: (-kv[1], kv[0]))]
    out += ["", f"{h}Latest {min(latest, len(rows))}"]
    for r in rows[-latest:][::-1]:
        who = r.get("check_id") or "no check"
        out.append(f"- {r.get('time', '?')} {r['kind']} ({who}): {_snip(r['text'])}")
    return "\n".join(out)


def cmd_feedback(args) -> int:
    """`agentest feedback summary [--file PATH] [--latest N] [--markdown]`"""
    path = feedback_path(args.file)
    if not path.is_file():
        print(f"No feedback file at {path}.\nFeedback is off unless you start the server with 'agentest mcp --feedback'. "
              "See docs/MCP-FEEDBACK.md.")
        return 0
    rows, skipped = read_records(path)
    if not rows:
        print(f"{path} holds no feedback notes yet." + (f" ({skipped} line(s) were not valid notes.)" if skipped else ""))
        return 0
    print(f"File: {path}" if not args.markdown else f"<!-- from {path.name} -->")
    print(summarize(rows, skipped, latest=max(1, args.latest), markdown=args.markdown))
    return 0
