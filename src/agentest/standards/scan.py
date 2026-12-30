"""`agentest scan`: judge your own traces, then write a "tested with agentest" badge you can paste into your README.

It is the same run as `agentest std run` (same checks, same verdicts, offline), followed by the badge file and the
Markdown snippets that link back to the repository. Nothing leaves the machine and nothing new is installed.

`agentest scan [PATH ...]`: each PATH is a trace file, as before, or a folder. A folder is searched for trace files,
and with no PATH the current folder is searched.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_URL = "https://github.com/srpadmanabhuni/agentest"
DEFAULT_BADGE = "agentest-badge.svg"
# A fixed image: it says "tested with agentest" whatever the result, so the docs call it "runs agentest", not "passes".
STATIC_BADGE_URL = "https://img.shields.io/badge/tested%20with-agentest-2ea44f"

# Folders a search never enters: version control, environments, caches and installed packages.
SKIP_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules", "__pycache__", ".tox", ".nox",
            ".mypy_cache", ".pytest_cache", ".ruff_cache", "site-packages", ".eggs"}
PROTO_SUFFIXES = (".pb", ".binpb")


def result_snippet(badge_path: str) -> str:
    """Markdown for the badge file written from this run, linked to the agentest repository."""
    return f"[![agentest]({badge_path})]({REPO_URL})"


def static_snippet() -> str:
    """Markdown for the fixed "tested with agentest" badge, linked to the agentest repository."""
    return f"[![tested with agentest]({STATIC_BADGE_URL})]({REPO_URL})"


def _has_resource_spans(obj) -> bool:
    return isinstance(obj, dict) and isinstance(obj.get("resourceSpans"), list)


def looks_like_trace(path: Path) -> bool:
    """True when a file found by a folder search is an OpenTelemetry trace export.

    JSON: the document is an object with a ``resourceSpans`` list.
    JSON lines: any record is an object with a ``resourceSpans`` list, so a leading logs-only
    record does not hide a later trace record.
    Protobuf: a ``.pb`` / ``.binpb`` file whose name contains ``otlp``.
    """
    suf = path.suffix.lower()
    try:
        if suf in PROTO_SUFFIXES:
            return "otlp" in path.name.lower() and path.stat().st_size > 0
        if suf not in (".json", ".jsonl", ".ndjson"):
            return False
        if path.stat().st_size > 200_000_000:
            return False
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return False
    if "resourceSpans" not in text:
        return False
    try:
        return _has_resource_spans(json.loads(text))
    except json.JSONDecodeError:
        pass
    except RecursionError:
        return False
    for line in text.splitlines():  # JSON lines: keep looking after a logs-only first record
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            return False
        except RecursionError:
            return False
        if _has_resource_spans(obj):
            return True
    return False


def find_traces(folder: Path) -> list[Path]:
    """Trace files under a folder, sorted, without entering SKIP_DIRS or following folder symlinks."""
    found: list[Path] = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.endswith(".egg-info"))
        for name in sorted(files):
            p = Path(root) / name
            if p.is_file() and looks_like_trace(p):
                found.append(p)
    return found


def resolve_inputs(paths: list[str]) -> tuple[list[str], list[str], list[str]]:
    """Split the PATHs into (trace files to judge, folders searched, folders where nothing was found).

    A PATH that is a file, or that does not exist, is passed on unchanged, so `std run` reports a bad file as before.
    """
    files: list[str] = []
    searched: list[str] = []
    empty: list[str] = []
    for raw in paths or ["."]:
        p = Path(raw)
        if p.is_dir():
            searched.append(raw)
            hits = [str(h) for h in find_traces(p)]
            if not hits:
                empty.append(raw)
            files += [h for h in hits if h not in files]
        elif raw not in files:
            files.append(raw)
    return files, searched, empty


def std_argv(args, files: list[str] | None = None) -> list[str]:
    """The `agentest std run` command line that `scan` stands for."""
    argv = ["std", "run"]
    given = list(args.files) if files is None else list(files)
    if getattr(args, "from_source", None):
        argv += ["--from", args.from_source, *given]
    else:
        argv += ["--otlp", *given]
    for flag, value in (("--card", args.card), ("--tools", args.tools), ("--declaration", args.declaration),
                        ("--ids", args.ids), ("--pack", args.pack), ("--config", args.config)):
        if value:
            argv += [flag, value]
    if getattr(args, "profile", None) is not None:
        argv += ["--profile", args.profile]
    if args.max_na is not None:
        argv += ["--max-na", str(args.max_na)]
    if args.strict:
        argv.append("--strict")
    if getattr(args, "badge_json", None):
        argv += ["--shields-out", args.badge_json]
    return argv + ["--badge-out", args.badge_out]


def _missing_parent(path: str) -> bool:
    parent = Path(path).parent
    return parent != Path() and not parent.is_dir()


def _resolved(path: str | Path) -> Path:
    return Path(path).expanduser().resolve()


def _output_collision(badge_out: str, badge_json: str | None, inputs: list[str]) -> str | None:
    """Return an error message when a badge path would overwrite an input or another output."""
    outputs = [("badge", _resolved(badge_out))]
    if badge_json:
        outputs.append(("badge JSON", _resolved(badge_json)))
    if len(outputs) == 2 and outputs[0][1] == outputs[1][1]:
        return (f"agentest scan: --badge-out and --badge-json both write {badge_out}; "
                "pass two different files")
    input_paths = {_resolved(p) for p in inputs if Path(p).exists()}
    for label, out in outputs:
        if out in input_paths:
            flag = "--badge-out" if label == "badge" else "--badge-json"
            return (f"agentest scan: {flag} {out} would overwrite an input trace; "
                    "pass another output path")
    return None


def cmd_scan(args) -> int:
    """Run the checks on the given traces, print the summary, write the badge and print the snippets."""
    from agentest.cli import build_parser
    from agentest.standards.cli import cmd_std

    badge = Path(args.badge_out)
    if _missing_parent(args.badge_out):
        print(f"agentest scan: the folder for {badge} does not exist; create it or pass another --badge-out", file=sys.stderr)
        return 2
    badge_json = getattr(args, "badge_json", None)
    if badge_json and _missing_parent(badge_json):
        print(f"agentest scan: the folder for {badge_json} does not exist; create it or pass another --badge-json", file=sys.stderr)
        return 2

    files, searched, empty = resolve_inputs(list(args.files))
    if searched and not files:
        where = ", ".join(empty)
        print(f"agentest scan: no trace files found in {where}; pass a trace file, or a folder that holds "
              "OpenTelemetry traces (JSON or JSON lines with resourceSpans, or .otlp.pb)", file=sys.stderr)
        return 2
    if not searched and not files:
        print("agentest scan: pass a trace file or a folder to search", file=sys.stderr)
        return 2
    collision = _output_collision(args.badge_out, badge_json, files)
    if collision:
        print(collision, file=sys.stderr)
        return 2

    std_args = build_parser().parse_args(std_argv(args, files))
    code = cmd_std(std_args)
    if code == 2 or not badge.is_file():  # bad input: std run already said what was wrong; no badge was written
        return code
    print()
    if searched:
        print(f"scanned {len(files)} trace file(s) found in {', '.join(searched)}")
    print(f"badge written to {badge}")
    print("Add it to your README (commit the file next to it); it links to the agentest repository:")
    print()
    print(f"  {result_snippet(args.badge_out)}")
    print()
    print("Or the fixed badge, which says you run agentest whatever the result:")
    print()
    print(f"  {static_snippet()}")
    if badge_json and Path(badge_json).is_file():
        print()
        print(f"shields.io endpoint JSON written to {badge_json}")
    return code
