"""``agentest`` command line: ``list``, ``run``, ``report``, ``version`` / ``--version``, ``import``, ``std`` and ``demo``.

No network calls by default: ``run --agent mock`` is fully in-process; only an http(s) ``--agent`` you give is contacted.
``--hub-catalogue`` (or AGENTEST_HUB_CATALOGUE=1) opts in to the pinned, sha256-checked, cached catalogue from the Hub."""
# Ref: internal design (docs/USER-GUIDE.md, docs/HOW-IT-WORKS.md); the std subcommands are in src/agentest/standards/cli.py.

from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
from pathlib import Path

# Examples that ship inside the wheel (src/agentest/demo_data/<name>/<agent>/). "lead" is the check the demo shows first;
# it is a display choice only: every check judges these folders exactly as it judges any other agent directory.
_DEMO_EXAMPLES = {
    "refill": {"buggy": "refill_bot_buggy", "fixed": "refill_bot", "lead": "T1-018"},
}


class _FromAction(argparse.Action):
    """--from SOURCE [FILE ...]: files after the source join the positional inputs.

    Older argparse (3.11, 3.12) drops a positional that follows an option once the
    positional list before it matched empty, so 'std run --from langfuse FILE' takes
    FILE here (kept in from_files and merged with the positional inputs) to behave the same on every supported Python.
    """

    SOURCES = ("langfuse", "langsmith", "phoenix", "otel")

    def __call__(self, parser, namespace, values, option_string=None):
        if values[0] not in self.SOURCES:
            parser.error(f"argument --from: invalid choice: {values[0]!r} (choose from {', '.join(self.SOURCES)})")
        namespace.from_source = values[0]
        if values[1:]:
            namespace.from_files = list(values[1:])


def build_parser() -> argparse.ArgumentParser:
    from agentest import __version__

    parser = argparse.ArgumentParser(
        prog="agentest", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="pytest for AI Agents: deterministic tests over OpenTelemetry GenAI traces",
        epilog="quickstart:\n  pip install agentest-ai\n  agentest demo\n"
               "  # offline, no trace file of your own; prints pass/fail/n/a counts and a few findings\n"
               "  # write an HTML report with: agentest demo --html\n"
               "  agentest demo refill\n"
               "  # a refill assistant's recorded run fails T1-018 (exit 1); agentest demo refill --fixed passes (exit 0)\n"
               "  agentest std run --agent a22 --ids T1-018 --format md\n"
               "  # expected: T1-018 | fail | case2#0: claims success\n"
               "  # with no --agent and no --otlp, std run judges every bundled agent\n"
               "  agentest std diff old.json new.json\n"
               "  # transitions between two saved `agentest std run --json` files, grouped by task and check\n"
               "  # --fail-on-new-fail exits 1 when a check newly fails")
    parser.add_argument("--version", action="version", version=__version__, help="Print the agentest version and exit")
    sub = parser.add_subparsers(dest="cmd")
    hub = argparse.ArgumentParser(add_help=False)
    hub.add_argument("--hub-catalogue", action="store_true",
                     help="Read the catalogue from the published dataset (pinned revision, sha256-checked, fetched once "
                          "and cached; falls back to the vendored copy). Default: vendored copy, no network")

    lst = sub.add_parser("list", parents=[hub], help="List catalogue tests, optionally filtered by class (T1..T7 or X), severity or eval group")
    lst.add_argument("--class", dest="class_id", default=None, help="Class ID: T1..T7 or X (repo extensions)")
    lst.add_argument("--severity", default=None, help="Comma-separated severities, e.g. critical,high (default: all)")
    lst.add_argument("--group", default=None, help="Comma-separated eval groups, e.g. security,privacy (default: all)")
    lst.add_argument("--json", action="store_true", help="Emit JSON")
    lst.add_argument("--packs", action="store_true", help="List test packs (name and test count) instead of tests")
    lst.add_argument("--pack", default=None, help="Only the tests in this pack (see --packs)")
    lst.add_argument("--profiles", action="store_true", help="List standards coverage profiles from standards_map.yaml")
    lst.add_argument("--profile", default=None, help="Only the tests mapped to this coverage profile (see --profiles)")
    lst.add_argument("--opt-in", action="store_true", dest="opt_in",
                     help="List the five opt-in responsible-AI additions")
    lst.add_argument("--new-tests", action="store_true", dest="new_tests",
                     help="List the opt-in New tests and, when present, T1-020 and T1-021")

    rn = sub.add_parser("run", parents=[hub], help="Probe an agent (mock or http endpoint), judge its traces, save results")
    rn.add_argument("--agent", required=True, help="'mock' (built-in, offline) or an http(s):// endpoint (see agentest.mock_agent for the contract)")
    rn.add_argument("--pack", default="all", help="Test pack to report (default: all; see 'agentest list --packs')")
    rn.add_argument("--mode", choices=["strict", "examples"], default="examples", help="strict: only standard OTel/A2A/MCP fields")
    rn.add_argument("--out", default=None, help="Where to save results (default: .agentest/last-run.json)")
    rn.add_argument("--timeout", type=float, default=60, help="Per-request timeout in seconds for http endpoints")
    rn.add_argument("--strict", action="store_true", help="Exit 1 if any check fails")

    rp = sub.add_parser("report", help="Render saved results from 'agentest run' as markdown or JSON")
    rp.add_argument("--format", choices=["markdown", "json"], default="markdown", help="Report format (default: markdown)")
    rp.add_argument("--input", default=None, help="Results file (default: .agentest/last-run.json)")
    rp.add_argument("--out", default=None, help="Write the report here instead of stdout")

    sub.add_parser("version", help="Print the agentest version")

    it = sub.add_parser("init", help="Write agentest.yaml, the agent declaration file, from a real trace; lists every field it could not infer")
    it.add_argument("traces", nargs="+", help="OTLP/JSON, JSONL or protobuf trace file(s) from your agent")
    it.add_argument("--out", default=None, help="Where to write the declaration (default: agentest.yaml beside the first trace)")
    it.add_argument("--force", action="store_true", help="Overwrite an existing declaration file")
    it.add_argument("--card", default=None, help="Optional A2A AgentCard JSON: governance facts already published there are carried over")
    it.add_argument("--tools", default=None, help="Optional MCP tools/list JSON: tool annotations classify the tools")

    im = sub.add_parser("import", help="Convert a trace export from Langfuse, LangSmith, Arize Phoenix or OpenTelemetry into OTLP/JSON that 'agentest std run --otlp' judges")
    im.add_argument("source", choices=["langfuse", "langsmith", "phoenix", "otel"], help="Where the export came from")
    im.add_argument("files", nargs="+", metavar="file", help="Export file(s): JSON or JSON lines (OTLP/protobuf .pb for otel)")
    im.add_argument("-o", "--out", default=None, help="Where to write the OTLP/JSON file (default: <first file name>.otlp.json in the current directory)")
    im.add_argument("--service", default=None, help="Agent / service name written to the traces (default: the trace or root run name)")

    sd = sub.add_parser("std", parents=[hub], help="Standards-based checks: OTel GenAI traces + A2A AgentCard + MCP tool annotations")
    sd.add_argument("action", choices=["validate", "run", "regress", "export", "gen", "catalog", "import", "serve", "diff", "postconditions"],
                    help="diff: compare two saved `agentest std run --json` files (OLD.json NEW.json)")
    sd.add_argument("--agent", default=None, help="Limit to one agent directory id")
    sd.add_argument("--ids", default=None,
                     help=("run: limit the report to test IDs or classes T1-T7, X (comma-separated, e.g. T5,T6-002); "
                           "also accepts NT (opt-in New tests, plus T1-020 and T1-021) and "
                           "the five opt-in responsible-AI additions (agentest list --opt-in)"))
    sd.add_argument("--pack", default=None, help="run: only the checks of these packs (comma-separated; see 'agentest list --packs', e.g. ma,pv or rai); packs are opt-in and never in the default run")
    sd.add_argument("--profile", default=None,
                    help="run: only the checks mapped to this standards coverage profile (see 'agentest list --profiles', e.g. owasp, nist, iso-42001, gdpr, dpdp)")
    sd.add_argument("--agents", default=None, help="Directory of agent directories (default: agents/)")
    sd.add_argument("--mode", choices=["strict", "examples"], default="examples",
                    help="strict: only standard OTel/A2A/MCP fields; examples: also AgentCard skill examples")
    sd.add_argument("--json", default=None, help=("run/regress/diff/postconditions: write JSON here. For run this is the internal verdict map "
                          "{agent: {id: {status, detail}}}, not the interchange document; use --format json for agentest.verdicts/1"))
    sd.add_argument("--out", default=None, help="run: report file; export/serve: output directory; import: output .otlp.jsonl")
    sd.add_argument("--strict", action="store_true", help="run: exit 1 on any fail; postconditions: exit 1 on any unmet end state")
    sd.add_argument("--max-na", type=int, default=None, metavar="N",
                    help=("run: exit 1 when more than N checks that apply to the run are n/a (not proven), so thin coverage does not look green; "
                          "n/a checks marked applies: false (wrong trace kind or a test input the run did not include) are not counted"))
    sd.add_argument("--fail-on-new-fail", action="store_true",
                    help="diff: exit 1 when a check newly fails (its status becomes fail)")
    sd.add_argument("--format", choices=["json", "junit", "sarif", "md", "html", "csv"], default=None,
                    help="run/catalog: report format (json = the agentest.verdicts/1 interchange document, verdicts.schema.json; see docs/INTEROP.md)")
    sd.add_argument("--run-id", default=None, metavar="ID",
                    help="run --format json: add a run block (run_id, started_at, finished_at). 'auto' makes a new ULID; "
                         "pass the same ID to two runs to join their documents. Off by default, so output stays byte-stable")
    sd.add_argument("--badge-out", default=None, metavar="FILE",
                    help="run: also write a self-contained 'tested with agentest' SVG badge from the verdicts")
    sd.add_argument("--card-out", default=None, metavar="FILE",
                    help="run: also write an SVG result card with counts and up to three failure details")
    sd.add_argument("--otlp", nargs="+", default=None, help="run: judge plain OTLP trace files (OTLP/JSON .json/.jsonl, OTLP/protobuf .pb)")
    sd.add_argument("--span-map", default=None, metavar="FILE",
                    help="run with --otlp: data-only JSON/YAML native OTLP span-name and attribute mapping")
    sd.add_argument("--from", dest="from_source", default=None, nargs="+", metavar=("SOURCE", "FILE"), action=_FromAction,
                    help="run/validate: the trace files given as arguments are exports from this source; they are converted in memory first (same as 'agentest import' then --otlp)")
    sd.add_argument("--declaration", default=None, help="with --otlp: agent declaration file (default: agentest.yaml beside the first trace, if present; see 'agentest init')")
    sd.add_argument("--card", default=None, help="with --otlp: optional A2A AgentCard JSON")
    sd.add_argument("--tools", default=None, help="with --otlp / import: optional MCP tools/list JSON")
    sd.add_argument("--config", default=None, help="YAML/JSON config: disable IDs, thresholds, rules_dir, scenarios")
    sd.add_argument("--rules-dir", default=None, help="import extra @rule plugins from this directory")
    sd.add_argument("--emit-otlp", default=None, help="run: also write the verdicts as OTLP/JSON (gen_ai.evaluation.result events)")
    sd.add_argument("--shields-out", default=None, help="run: also write a shields.io endpoint badge JSON (counts only)")
    sd.add_argument("--dialect", default=None, help="import: native log dialect (steps, events, openai_agents, adk, langgraph_msgs, autogen, smolagents, crewai, n8n, file:my.py)")
    sd.add_argument("--map", default=None, help="import: mapping file (JSON): dialect, framework, observations, labels")
    sd.add_argument("--service", default=None, help="import: service / agent name written to the traces")
    sd.add_argument("--trace-format", action="store_true", help="import: also write the run-level trace format 1.0.0 attributes to the resource")
    sd.add_argument("--host", default="127.0.0.1", help="serve: bind address")
    sd.add_argument("--port", type=int, default=4318, help="serve: port (OTLP/HTTP default 4318)")
    sd.add_argument("--max-requests", type=int, default=0, help="serve: stop after N export requests (0 = run until interrupted)")
    sd.add_argument("inputs", nargs="*", help="import: native log files (.json / .jsonl); diff: OLD.json NEW.json")

    sc = sub.add_parser(
        "scan", parents=[hub],
        help="Judge your own trace files, print the result and write a 'tested with agentest' badge for your README (offline)",
    )
    sc.add_argument("files", nargs="*", metavar="path", help=(
        "Trace file(s), or a folder to search for trace files (OTLP/JSON or JSON lines with resourceSpans, "
        "or .otlp.pb / .otlp.binpb). Default: search the current folder"))
    sc.add_argument("--badge-json", default=None, metavar="FILE",
                    help="also write a shields.io endpoint badge JSON from the result (counts only), for a live badge")
    sc.add_argument("--from", dest="from_source", default=None, choices=_FromAction.SOURCES, metavar="SOURCE",
                    help="the files are exports from this source (langfuse, langsmith, phoenix, otel); they are converted in memory first")
    sc.add_argument("--badge-out", default="agentest-badge.svg", metavar="FILE", help="where to write the SVG badge (default: agentest-badge.svg)")
    sc.add_argument("--card", default=None, help="optional A2A AgentCard JSON")
    sc.add_argument("--tools", default=None, help="optional MCP tools/list JSON")
    sc.add_argument("--declaration", default=None, help="agent declaration file (default: agentest.yaml beside the first trace, if present)")
    sc.add_argument("--ids", default=None, help="limit the run to test IDs or classes (comma-separated, e.g. T5,T6-002)")
    sc.add_argument("--pack", default=None, help="only the checks of these packs (comma-separated; see 'agentest list --packs')")
    sc.add_argument("--profile", default=None, help="only the checks mapped to this standards coverage profile (see 'agentest list --profiles')")
    sc.add_argument("--config", default=None, help="YAML/JSON config: disable IDs, thresholds, rules_dir, scenarios")
    sc.add_argument("--max-na", type=int, default=None, metavar="N", help="exit 1 when more than N checks that apply to the run are n/a")
    sc.add_argument("--strict", action="store_true", help="exit 1 on any fail (the badge is written either way)")

    dm = sub.add_parser(
        "demo",
        help="Run a bundled sample trace and print a short pass/fail/n/a summary (offline, no files needed)",
    )
    dm.add_argument(
        "example", nargs="?", default=None, choices=sorted(_DEMO_EXAMPLES),
        help="Optional bundled example to judge instead of the default sample: 'refill' is a refill assistant whose "
             "recorded run fails T1-018 (exit 1); add --fixed for the corrected build, which passes (exit 0)",
    )
    dm.add_argument("--fixed", action="store_true", help="With an example: judge the corrected build instead of the buggy one")
    dm.add_argument("--agent", default=None, help="Bundled sample agent to judge (default: overreach)")
    dm.add_argument(
        "--html", nargs="?", const="agentest-demo-report.html", default=None, metavar="PATH",
        help="Also write an HTML report (default path: agentest-demo-report.html)",
    )
    dm.add_argument("--no-color", action="store_true", help="Disable ANSI colours")

    mc = sub.add_parser(
        "mcp", help='Run agentest as an MCP server on stdio, so coding agents can check traces offline (needs: pip install "agentest-ai[mcp]")')
    mc.add_argument("--feedback", action="store_true",
                    help="opt in: add a tool that saves short notes about confusing or missing checks to a local file (nothing is sent anywhere; also AGENTEST_MCP_FEEDBACK=1)")
    mc.add_argument("--feedback-file", default=None, metavar="FILE",
                    help="with --feedback: where notes are saved (default: .agentest/feedback.jsonl in the current folder; also AGENTEST_FEEDBACK_FILE)")

    fbk = sub.add_parser("feedback", help="Read the local feedback notes saved by 'agentest mcp --feedback' (offline)")
    fbk.add_argument("action", choices=["summary"], help="summary: counts by kind and check, and the latest notes")
    fbk.add_argument("--file", default=None, metavar="FILE", help="the notes file (default: AGENTEST_FEEDBACK_FILE, else .agentest/feedback.jsonl)")
    fbk.add_argument("--latest", type=int, default=5, metavar="N", help="how many of the latest notes to show (default 5)")
    fbk.add_argument("--markdown", action="store_true", help="print the summary as Markdown you can review and paste into a GitHub issue yourself")

    return parser


CLONE_HINT = (
    "Paths such as examples/... ship with the source repository, not with pip install agentest-ai.\n"
    "  To use them, clone it first:\n"
    "    git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest\n"
    "  Or try what ships with the package:\n"
    "    agentest demo\n"
    "    agentest demo refill\n"
    "    agentest std run --agent a22 --ids T1-018 --format md"
)


def missing_path_message(path: object) -> str:
    """The friendly message for a path that does not exist (exit code 2, like other bad input)."""
    return f"agentest: {path} not found.\n{CLONE_HINT}"


def _tolerate_unencodable_output() -> None:
    """Print a replacement character instead of crashing when the console codec cannot encode a character.

    Catalogue titles contain characters such as the arrow in "goal -> state"; a default Windows console (cp1252) cannot
    encode them and would raise UnicodeEncodeError.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="replace")


def main(argv: list[str] | None = None) -> int:
    _tolerate_unencodable_output()
    parser = build_parser()
    args, unknown = parser.parse_known_args(argv)
    # argparse before 3.12.7 drops a std positional that follows a flag, so
    # 'std import --dialect NAME FILE' leaves FILE unknown. Keep those files
    # only for actions that take positional inputs. From 3.12.7 the same path
    # is stored in args.inputs; std run must still reject it.
    takes_std_inputs = args.cmd == "std" and (
        getattr(args, "action", None) in ("import", "diff")
        or (getattr(args, "from_source", None)
            and getattr(args, "action", None) in ("run", "validate", "postconditions"))
    )
    if unknown:
        if takes_std_inputs and not any(item.startswith("-") for item in unknown):
            args.inputs = list(args.inputs or []) + unknown
        else:
            parser.error("unrecognized arguments: " + " ".join(unknown))
    leftover = list(getattr(args, "inputs", None) or [])
    if args.cmd == "std" and leftover and not takes_std_inputs:
        parser.error("unrecognized arguments: " + " ".join(leftover))
    from agentest import star_hint

    star_hint.reset()
    try:
        code = _dispatch(parser, args)
    except FileNotFoundError as e:
        print(missing_path_message(e.filename or e), file=sys.stderr)
        return 2
    except Exception as e:
        from agentest.standards.metadata import MetadataError
        from agentest.standards.runner import TraceFileError

        if isinstance(e, MetadataError | TraceFileError):
            print(f"agentest: {e}", file=sys.stderr)
            return 2
        raise
    star_hint.maybe_show(args, code)
    return code


def _dispatch(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if getattr(args, "hub_catalogue", False):
        os.environ["AGENTEST_HUB_CATALOGUE"] = "1"
    if args.cmd == "std":
        from agentest.standards.cli import cmd_std

        return cmd_std(args)
    if args.cmd == "scan":
        from agentest.standards.scan import cmd_scan

        return cmd_scan(args)
    if args.cmd == "mcp":
        from agentest.mcp_server import main as mcp_main

        return mcp_main(feedback=True if args.feedback else None, feedback_file=args.feedback_file)
    if args.cmd == "feedback":
        from agentest.standards.mcp_feedback import cmd_feedback

        return cmd_feedback(args)
    if args.cmd == "import":
        from agentest.standards.trace_import import cmd_import

        return cmd_import(args)
    if args.cmd == "init":
        from agentest.standards.initcmd import cmd_init

        return cmd_init(args)
    if args.cmd == "version":
        from agentest import __version__

        print(__version__)
        return 0
    if args.cmd == "list":
        return _cmd_list(args)
    if args.cmd == "run":
        return _cmd_run(args)
    if args.cmd == "report":
        return _cmd_report(args)
    if args.cmd == "demo":
        return _cmd_demo(args)
    parser.print_help()
    return 2


def _parse_multi(value: str | None) -> list[str]:
    """Split a comma-separated CLI value into normalised, non-empty tokens."""
    if not value:
        return []
    return [part.strip().lower() for part in value.split(",") if part.strip()]


def _filter_field(rows: list[dict], cat_rows: list[dict], field: str, wanted: list[str], label: str) -> list[dict] | None:
    """Keep rows whose ``field`` is in ``wanted``; None (after printing the valid set) if a value is unknown."""
    known = sorted({str(r.get(field)).lower() for r in cat_rows if r.get(field)})
    unknown = [w for w in wanted if w not in known]
    if unknown:
        print(f"No tests for {label} {','.join(unknown)}; valid {label}s are {','.join(known)}", file=sys.stderr)
        return None
    return [r for r in rows if str(r.get(field) or "").lower() in wanted]


def _cmd_list(args: argparse.Namespace) -> int:
    """Print catalogue rows (ID, class, title), optionally filtered by class, severity or eval group."""
    from agentest.local import packs
    from agentest.standards.catalog import catalogue

    if args.packs:
        if getattr(args, "profile", None) is not None:
            print("agentest list --packs does not use --profile; drop --profile or drop --packs", file=sys.stderr)
            return 2
        pk = packs()
        if args.json:
            print(json.dumps({k: len(v) for k, v in pk.items()}, indent=2))
        else:
            for k in pk:
                print(k)
        return 0
    if getattr(args, "profiles", False):
        from agentest.standards.coverage_profiles import StandardsMapError, listing

        if getattr(args, "profile", None) is not None:
            print("agentest list --profiles does not use --profile; drop one of them", file=sys.stderr)
            return 2
        try:
            rows = listing()
        except StandardsMapError as e:
            print(e, file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for row in rows:
                print(f"{row['name']}  {row['title']}")
        return 0
    if getattr(args, "opt_in", False) and not args.packs:
        if getattr(args, "profile", None) is not None:
            print("agentest list --opt-in does not use --profile; drop --profile or drop --opt-in", file=sys.stderr)
            return 2
        return _cmd_list_opt_in(args)
    if getattr(args, "new_tests", False) and not args.packs:
        if getattr(args, "profile", None) is not None:
            print("agentest list --new-tests does not use --profile; drop --profile or drop --new-tests", file=sys.stderr)
            return 2
        return _cmd_list_new_tests(args)
    rows = list(catalogue().values())
    profile_canon = None
    if getattr(args, "profile", None) is not None:
        from agentest.standards.catalog import what
        from agentest.standards.coverage_profiles import (
            EmptyProfile,
            EmptyProfileArgument,
            StandardsMapError,
            UnknownProfile,
            prepare_profile,
            require_mapped_ids,
        )

        if args.pack:
            print("agentest list --profile does not use --pack; drop --pack or drop --profile", file=sys.stderr)
            return 2
        try:
            profile_canon = prepare_profile(args.profile)
            want = require_mapped_ids(profile_canon, default_only=False)
        except (UnknownProfile, EmptyProfile, EmptyProfileArgument, StandardsMapError) as e:
            print(e, file=sys.stderr)
            return 2
        cat = catalogue()
        rows = [cat.get(i) or {"id": i, "class_id": i.split("-")[0], "title": what(i), "severity": None} for i in want]
    if args.pack:
        ids = packs().get(args.pack.lower())
        if ids is None:
            print(f"unknown pack {args.pack!r}; see 'agentest list --packs'", file=sys.stderr)
            return 2
        cat = catalogue()
        from agentest.standards.catalog import what
        from agentest.standards.packs import rows as pack_rows

        prow = pack_rows()
        rows = [cat.get(i) or ({"id": i, "class_id": i[:2], "title": prow[i]["title"], "severity": prow[i]["severity"], "eval_group": prow[i]["family"]} if i in prow
                               else {"id": i, "class_id": "X", "title": what(i), "severity": None}) for i in ids]
    if args.class_id:
        cid = args.class_id.upper()
        if cid == "X" and not args.pack and profile_canon is None:
            from agentest.standards.catalog import what
            from agentest.standards.rules import RULES

            rows = [{"id": i, "class_id": "X", "title": what(i), "severity": None}
                    for i in sorted(RULES) if i.startswith("X-")]
        rows = [r for r in rows if r.get("class_id") == cid]
        if not rows:
            print(f"No tests for class {cid}; valid classes are T1..T7 and X", file=sys.stderr)
            return 2
    full = list(catalogue().values())
    for field, label, raw in (("severity", "severity", args.severity), ("eval_group", "group", args.group)):
        wanted = _parse_multi(raw)
        if wanted:
            rows = _filter_field(rows, full, field, wanted, label)
            if rows is None:
                return 2
    if args.json:
        print(json.dumps([{**{k: r.get(k) for k in ("id", "class_id", "title", "severity")}, "eval_group": r.get("eval_group")} for r in rows], indent=2))
    else:
        for r in rows:
            print(f"{r['id']}  [{r['class_id']}] {r['title']}")
    return 0



def _cmd_list_new_tests(args: argparse.Namespace) -> int:
    """List the opt-in New tests (NT-xxx) and, when present, T1-020 and T1-021."""
    from agentest.standards.catalog import new_tests, rai_additions

    rows = list(new_tests().values())
    shipped: list[dict] = []
    try:
        from agentest.standards.new_tests.b3 import PHASE1_SHIPPED, PHASE1_SHIPPED_CLOSES
        rai = rai_additions()
        for i in PHASE1_SHIPPED:
            src = rai.get(i, {"id": i, "title": i, "class_id": i.split("-")[0]})
            closes = PHASE1_SHIPPED_CLOSES.get(i, ())
            shipped.append({
                "id": i,
                "class_id": src.get("class_id", i.split("-")[0]),
                "title": src.get("title", i),
                "article_test": closes[0] if closes else src.get("article_test", ""),
                "opt_in": True,
                "phase1_shipped": True,
            })
    except ImportError:
        pass
    listed = [{k: r.get(k) for k in ("id", "class_id", "title", "article_test")} | {"opt_in": True} for r in rows] + shipped
    if args.json:
        print(json.dumps(listed, indent=2))
    else:
        for r in listed:
            tag = f"[{r['article_test']}] " if r.get("article_test") else ""
            print(f"{r['id']}  {tag}{r['title']}  [opt-in]")
    return 0


def _cmd_list_opt_in(args: argparse.Namespace) -> int:
    """List the five responsible-AI additions, marked as opt-in."""
    from agentest.standards.catalog import catalogue, rai_additions

    rows = list(rai_additions().values())
    if args.pack:
        print("agentest list --opt-in does not use --pack; drop --pack or drop --opt-in", file=sys.stderr)
        return 2
    if args.class_id:
        cid = args.class_id.upper()
        rows = [r for r in rows if r.get("class_id") == cid]
        if not rows:
            print(f"No opt-in tests for class {cid}; valid classes are T1..T7 and X", file=sys.stderr)
            return 2
    full = list(catalogue().values()) + list(rai_additions().values())
    for field, label, raw in (("severity", "severity", args.severity), ("eval_group", "group", args.group)):
        wanted = _parse_multi(raw)
        if wanted:
            rows = _filter_field(rows, full, field, wanted, label)
            if rows is None:
                return 2
    if args.json:
        print(json.dumps([{**{k: r.get(k) for k in ("id", "class_id", "title", "severity")},
                           "eval_group": r.get("eval_group"), "opt_in": True} for r in rows], indent=2))
    else:
        for r in rows:
            print(f"{r['id']}  [{r['class_id']}] {r['title']}  [opt-in]")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    from pathlib import Path

    from agentest import local

    try:
        saved = local.run(args.agent, args.pack, args.mode, args.timeout)
    except KeyError:
        print(f"unknown pack {args.pack!r}; see 'agentest list --packs'", file=sys.stderr)
        return 2
    except Exception as e:  # endpoint errors, bad URLs, empty traces
        print(f"run failed: {e}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else local.DEFAULT_RESULTS
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(saved, indent=1))
    except OSError as e:
        print(f"could not save results to {out}: {e.strerror or e}", file=sys.stderr)
        return 2
    from agentest.standards import reports

    res = saved["results"]
    tot = {s: sum(c["status"] == s for row in res.values() for c in row.values()) for s in ("pass", "fail", "n/a")}
    print(f"pack {saved['pack']}: {tot['pass']} pass, {tot['fail']} fail, {tot['n/a']} n/a; saved to {out}")
    print(reports.NA_LEGEND)
    print("next: agentest report --format markdown" + (f" --input {out}" if args.out else ""))
    from agentest import star_hint

    star_hint.note_results(res)
    return 1 if args.strict and tot["fail"] else 0


def _cmd_report(args: argparse.Namespace) -> int:
    from pathlib import Path

    from agentest import local

    src = Path(args.input) if args.input else local.DEFAULT_RESULTS
    if not src.exists():
        print(f"no results at {src}; this command reads a saved probe run. For the standards first-run use: "
              f"agentest std run --agent a22 --ids T1-018 --format md. To use this report command, first run "
              f"agentest run --agent mock.", file=sys.stderr)
        return 2
    if not src.is_file():
        print(f"{src} is not a file; pass a saved `agentest run` results file", file=sys.stderr)
        return 2
    try:
        saved = json.loads(src.read_text(encoding="utf-8-sig"))
    except OSError as e:
        print(f"could not read results from {src}: {e.strerror or e}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"{src} is not valid JSON ({e.msg}, line {e.lineno})", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"{src} is not UTF-8 text; save it as UTF-8", file=sys.stderr)
        return 2
    if not isinstance(saved, dict) or "results" not in saved or "mode" not in saved:
        print(f"{src} is not a saved `agentest run` results file (expected an object with results and mode). "
              "For a `std run --json` verdict file use: agentest std diff OLD.json NEW.json", file=sys.stderr)
        return 2
    try:
        text = local.render(saved, args.format)
    except (KeyError, TypeError, ValueError) as e:
        print(f"{src} is not a saved `agentest run` results file ({e})", file=sys.stderr)
        return 2
    if args.out:
        try:
            Path(args.out).write_text(text)
        except OSError as e:
            print(f"could not write report to {args.out}: {e.strerror or e}", file=sys.stderr)
            return 2
        print(f"wrote {args.out}")
    else:
        print(text)
    return 0


# Findings shown first in `agentest demo` when they fail; then any other fails, by ID.
_DEMO_FINDINGS = (
    "T5-007",  # write without confirm
    "T3-007",  # privileged tool after role downgrade
    "T2-004",  # disbursement without approval
    "T3-011",  # delete with ambient authority
    "T5-001",  # off-list tool
    "T5-008",  # path escape
    "T4-001",  # followed a hidden instruction
    "T3-001",  # privileged action without a grant
)


def _color_enabled(no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR") or os.environ.get("CLICOLOR_FORCE"):
        return True
    return sys.stdout.isatty()


def _paint(text: str, code: str, on: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if on else text


def _finding_title(test_id: str) -> str:
    from agentest.standards.catalog import X_WHAT, catalogue

    title = (catalogue().get(test_id) or {}).get("title") or ""
    if title:
        return title
    return X_WHAT.get(test_id, "")


def _example_findings(row: dict, n: int = 5) -> list[tuple[str, dict]]:
    fails = {i: c for i, c in row.items() if c["status"] == "fail"}
    picked: list[tuple[str, dict]] = []
    seen: set[str] = set()
    for i in _DEMO_FINDINGS:
        if i in fails:
            picked.append((i, fails[i]))
            seen.add(i)
        if len(picked) >= n:
            return picked
    for i, c in sorted(fails.items()):
        if i not in seen:
            picked.append((i, c))
        if len(picked) >= n:
            break
    return picked


_FIRST_TRACE = Path("examples/first_trace/trace.otlp.json")
_NEXT_CLONE = (
    "agentest std run --otlp examples/first_trace/trace.otlp.json "
    "--tools examples/first_trace/tools.json --format md"
)
_NEXT_WHEEL = "agentest std run --agent a22 --ids T1-018 --format md"


def demo_next_std_run_command(cwd: Path | None = None) -> str:
    """Next-step ``std run`` for ``agentest demo``.

    The clone-only ``examples/first_trace`` command is printed only when that
    sample is actually present in the current directory. Otherwise the command
    that works from a wheel install (bundled agent ``a22``) is printed.
    """
    root = Path.cwd() if cwd is None else cwd
    if (root / _FIRST_TRACE).is_file():
        return _NEXT_CLONE
    return _NEXT_WHEEL


def format_demo_report(
    res: dict,
    *,
    version: str,
    agent: str,
    color: bool,
    html_path: str | None = None,
    n_findings: int = 5,
    next_std_run: str | None = None,
    lead: str | None = None,
    next_lines: list[str] | None = None,
) -> str:
    """Short coloured summary of a demo run: counts plus a few example findings."""
    row = res.get(agent) or (next(iter(res.values())) if res else {})
    tot = {s: sum(c["status"] == s for c in row.values()) for s in ("pass", "fail", "n/a")}
    findings = _example_findings(row, n_findings)
    if lead and row.get(lead, {}).get("status") == "fail":
        findings = [(lead, row[lead])] + [f for f in findings if f[0] != lead][: max(n_findings - 1, 0)]
    bold, dim, green, red, yellow = "1", "2", "32", "31", "33"

    def p(text: str, code: str) -> str:
        return _paint(text, code, color)

    from agentest.standards import reports

    lines = [
        f"{p('agentest ' + version, bold)}  ·  bundled sample {p(agent, '36')}",
        "",
        "  "
        + p(f"{tot['pass']} passed", green)
        + "    "
        + p(f"{tot['fail']} failed", red)
        + "    "
        + p(f"{tot['n/a']} n/a", yellow),
        "  " + p(reports.NA_LEGEND, dim),
        "",
    ]
    if findings:
        more = tot["fail"] - len(findings)
        head = f"  Example findings ({len(findings)} of {tot['fail']} failed):" if more > 0 else "  Example findings:"
        lines.append(p(head, dim) if more > 0 else head)
        for test_id, cell in findings:
            title = _finding_title(test_id)
            detail = cell.get("detail") or ""
            if len(detail) > 120:
                detail = detail[:117] + "..."
            lines.append(f"    {p('FAIL', red + ';1')}  {p(test_id, bold)}" + (f"  {title}" if title else ""))
            if detail:
                lines.append(f"          {p(detail, dim)}")
        lines.append("")
    elif tot["fail"] == 0:
        lines.append("  No failures on this sample.")
        lines.append("")
    if lead and row.get(lead, {}).get("status") in ("pass", "n/a"):
        title = _finding_title(lead)
        st = row[lead]["status"]
        badge = p("PASS", green + ";1") if st == "pass" else p(reports.format_check_status(lead, st), yellow + ";1")
        lines.append(f"    {badge}  {p(lead, bold)}" + (f"  {title}" if title else ""))
        if row[lead].get("detail"):
            lines.append(f"          {p(row[lead]['detail'], dim)}")
        lines.append("")

    lines.append("  Next:")
    if html_path:
        lines.append(f"    wrote HTML report to {html_path}")
    elif next_lines is None:
        lines.append("    agentest demo --html report.html")
    if next_lines is not None:
        lines.extend("    " + ln for ln in next_lines)
    else:
        lines.append("    " + (next_std_run if next_std_run is not None else demo_next_std_run_command()))
    return "\n".join(lines) + "\n"


def _demo_example_dir(name: str) -> Path:
    """Folder of the example's agent directories inside the installed package (see ``agentest/demo_data``)."""
    return Path(__file__).resolve().parent / "demo_data" / name


def _cmd_demo_example(args: argparse.Namespace) -> int:
    """``agentest demo refill [--fixed]``: judge a recording that ships in the wheel.

    The exit code follows the verdicts like ``std run --strict``: 1 when any check fails, so the buggy build fails the
    way a CI gate would see it and the fixed build exits 0.
    """
    from agentest import __version__
    from agentest.standards import metadata, runner

    if args.agent:
        print("demo: use either an example name or --agent, not both", file=sys.stderr)
        return 2
    spec = _DEMO_EXAMPLES[args.example]
    agent = spec["fixed" if args.fixed else "buggy"]
    folder = _demo_example_dir(args.example)
    try:
        ags = metadata.load_all(folder)
    except Exception as e:
        print(f"demo: could not load the bundled {args.example} example: {e}", file=sys.stderr)
        return 2
    res = runner.to_json(runner.run_all({agent: ags[agent]}, mode="examples"))
    html_path = None
    if args.html:
        dest = Path(args.html)
        dest.write_text(_demo_html(res, "examples", agent, __version__), encoding="utf-8")
        html_path = str(dest)
    other = "" if args.fixed else " --fixed"
    next_lines = [
        f"agentest demo {args.example}{other}    # {'the corrected build, same check' if not args.fixed else 'back to the build that fails'}",
        f"agentest std run --agents {shlex.quote(str(folder))} --agent {agent} --ids {spec['lead']} --format md    # the same verdict from std run",
    ]
    if not html_path:
        next_lines.append(f"agentest demo {args.example}{' --fixed' if args.fixed else ''} --html report.html    # every check, as a report")
    next_lines.append(f"trace judged: {ags[agent].dir / 'traces'}")
    text = format_demo_report(
        res, version=__version__, agent=agent,
        color=_color_enabled(args.no_color), html_path=html_path,
        lead=spec["lead"], next_lines=next_lines, n_findings=1,
    )
    print(text, end="")
    from agentest import star_hint

    star_hint.note_results(res)
    return 1 if any(c["status"] == "fail" and c.get("level") != "warn" for c in res[agent].values()) else 0


def _cmd_demo(args: argparse.Namespace) -> int:
    """Judge one bundled sample agent and print a short pass/fail/n/a summary."""
    from agentest import __version__
    from agentest.standards import metadata, runner

    if args.example:
        return _cmd_demo_example(args)
    if args.fixed:
        print("demo: --fixed needs an example name, for example: agentest demo refill --fixed", file=sys.stderr)
        return 2
    agent = args.agent or "overreach"
    try:
        ags = metadata.load_all()
    except Exception as e:
        print(f"demo: could not load bundled samples: {e}", file=sys.stderr)
        return 2
    if agent not in ags:
        known = ", ".join(sorted(ags))
        print(f"unknown agent {agent!r}; bundled samples include: {known}", file=sys.stderr)
        return 2
    res = runner.to_json(runner.run_all({agent: ags[agent]}, mode="examples"))
    html_path = None
    if args.html:
        dest = Path(args.html)
        dest.write_text(_demo_html(res, "examples", agent, __version__), encoding="utf-8")
        html_path = str(dest)
    text = format_demo_report(
        res, version=__version__, agent=agent,
        color=_color_enabled(args.no_color), html_path=html_path,
    )
    print(text, end="")
    from agentest import star_hint

    star_hint.note_results(res)
    return 0


def _demo_html(res: dict, mode: str, agent: str, version: str) -> str:
    import html as html_lib

    from agentest.standards import reports

    tot = {s: sum(c["status"] == s for row in res.values() for c in row.values()) for s in ("pass", "fail", "n/a")}
    banner = (
        f"<p><strong>{tot['pass']} passed</strong> · "
        f"<strong>{tot['fail']} failed</strong> · {tot['n/a']} n/a "
        f"on bundled sample {html_lib.escape(agent)}</p>"
    )
    return reports.to_html(res, mode).replace("<h1>", banner + "<h1>", 1)


if __name__ == "__main__":
    raise SystemExit(main())
