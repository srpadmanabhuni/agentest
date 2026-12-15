"""`agentest scan`: judge your own traces, then write a "tested with agentest" badge you can paste into your README.

It is the same run as `agentest std run` (same checks, same verdicts, offline), followed by the badge file and the
Markdown snippets that link back to the repository. Nothing leaves the machine and nothing new is installed.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_URL = "https://github.com/srpadmanabhuni/agentest"
DEFAULT_BADGE = "agentest-badge.svg"
# A fixed image: it says "tested with agentest" whatever the result, so the docs call it "runs agentest", not "passes".
STATIC_BADGE_URL = "https://img.shields.io/badge/tested%20with-agentest-2ea44f"


def result_snippet(badge_path: str) -> str:
    """Markdown for the badge file written from this run, linked to the agentest repository."""
    return f"[![agentest]({badge_path})]({REPO_URL})"


def static_snippet() -> str:
    """Markdown for the fixed "tested with agentest" badge, linked to the agentest repository."""
    return f"[![tested with agentest]({STATIC_BADGE_URL})]({REPO_URL})"


def std_argv(args) -> list[str]:
    """The `agentest std run` command line that `scan` stands for."""
    argv = ["std", "run"]
    if getattr(args, "from_source", None):
        argv += ["--from", args.from_source, *args.files]
    else:
        argv += ["--otlp", *args.files]
    for flag, value in (("--card", args.card), ("--tools", args.tools), ("--declaration", args.declaration),
                        ("--ids", args.ids), ("--pack", args.pack), ("--config", args.config)):
        if value:
            argv += [flag, value]
    if args.max_na is not None:
        argv += ["--max-na", str(args.max_na)]
    if args.strict:
        argv.append("--strict")
    return argv + ["--badge-out", args.badge_out]


def cmd_scan(args) -> int:
    """Run the checks on the given traces, print the summary, write the badge and print the snippets."""
    from agentest.cli import build_parser
    from agentest.standards.cli import cmd_std

    badge = Path(args.badge_out)
    if badge.parent != Path() and not badge.parent.is_dir():
        print(f"agentest scan: the folder for {badge} does not exist; create it or pass another --badge-out", file=sys.stderr)
        return 2
    std_args = build_parser().parse_args(std_argv(args))
    code = cmd_std(std_args)
    if code == 2 or not badge.is_file():  # bad input: std run already said what was wrong; no badge was written
        return code
    print()
    print(f"badge written to {badge}")
    print("Add it to your README (commit the file next to it); it links to the agentest repository:")
    print()
    print(f"  {result_snippet(args.badge_out)}")
    print()
    print("Or the fixed badge, which says you run agentest whatever the result:")
    print()
    print(f"  {static_snippet()}")
    return code
