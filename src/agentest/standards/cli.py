"""``agentest std``: the standards-based engine (validate, run, regress, export, gen, catalog, import, serve, diff)."""
# Ref: internal design (docs/standards/DEVELOPER-GUIDE.md); output formats cite their specs in reports.py, trace input in otel.py.

from __future__ import annotations

import json
import sys
from contextlib import ExitStack
from pathlib import Path


class StdInputError(ValueError):
    """``std run --otlp`` was given a path or JSON document it cannot stage.

    Only this input check raises it. Rule failures and other reader errors are left alone.
    """


class UnknownTestIds(ValueError):
    """``std run --ids`` named a test id or class this build does not know."""

    def __init__(self, unknown: list[str]):
        self.unknown = list(unknown)
        super().__init__(
            f"unknown test IDs: {', '.join(self.unknown)}. "
            "List catalogue IDs with: agentest list. "
            "List opt-in responsible-AI additions with: agentest list --opt-in"
        )


def restrict_ids(res: dict, ags: dict, ids: str, mode: str) -> dict:
    """Apply a ``std run --ids`` selection to a finished verdict map.

    The map is the object ``--json`` writes. Opt-in ids are judged and merged, then every
    check outside the selection is dropped. Unknown ids raise ``UnknownTestIds``.
    """
    from agentest.standards import runner
    from agentest.standards.catalog import ANNOTATION_IDS, EXPERIMENTAL_IDS, OPT_IN_X_IDS
    from agentest.standards.packs import pack_rules
    from agentest.standards.rules import OPT_IN_ADDITIONS, default_rule_ids

    default_ids = set(default_rule_ids())
    opt_in = OPT_IN_ADDITIONS.union(ANNOTATION_IDS, OPT_IN_X_IDS, EXPERIMENTAL_IDS, pack_rules())
    known = default_ids | opt_in
    classes = {f"T{i}" for i in range(1, 8)} | {"X"}
    from agentest.standards.aliases import resolve_selection

    ids = resolve_selection(ids)  # readable names such as "unearned-success" stand for their IDs
    want, unknown = set(), []
    for item in (x.strip() for x in ids.split(",") if x.strip()):
        if item == "NT":
            want.update(i for i in OPT_IN_ADDITIONS if i.startswith("NT-"))
            try:
                from agentest.standards.new_tests.b3 import PHASE1_SHIPPED
            except ImportError:
                PHASE1_SHIPPED = ()
            want.update(PHASE1_SHIPPED)  # T1-020, T1-021 when batch 3 is present
        elif item in classes:
            # Class shorthand stays on the default set (+ plugins), not the opt-in additions.
            want.update(i for i in default_ids if i.startswith(item + "-"))
        elif item in known:
            want.add(item)
        else:
            unknown.append(item)
    unknown = sorted(set(unknown))
    if unknown:
        raise UnknownTestIds(unknown)
    selected = sorted(want & opt_in)
    if selected:
        extra = runner.to_json(runner.run_all(ags, mode=mode, ids=selected))
        for k, row in extra.items():
            res.setdefault(k, {}).update(row)
    return {k: {i: c for i, c in row.items() if i in want} for k, row in res.items()}


def format_run_summary(res: dict, mode: str, declared: set[str] | None = None) -> str:
    """The summary 'agentest std run' prints for a finished run. For an agent that has a declaration file, a coverage line
    (assessed, needs a declaration, needs a scenario) comes first; without one the output is unchanged."""
    from agentest.standards import reports

    lines = [f"{k} coverage: {reports.coverage_line(row)}" for k, row in res.items() if k in (declared or ())]
    for k, row in res.items():
        failed = sorted(i for i, c in row.items() if c["status"] == "fail")
        n_pass = sum(c["status"] == "pass" for c in row.values())
        line = f"{k}: {n_pass} pass, {len(failed)} fail"
        if failed:
            line += f" ({', '.join(failed)})"
        lines.append(line)
    tot = {s: sum(c["status"] == s for row in res.values() for c in row.values()) for s in ("pass", "fail", "n/a")}
    lines.append(f"total: {tot['pass']} pass, {tot['fail']} fail, {tot['n/a']} n/a over {len(res)} agent(s) ({mode})")
    return "\n".join(lines)


def _require_file(path) -> Path:
    p = Path(path)
    if not p.is_file():
        raise StdInputError(f"{p} is not a file; pass an existing OTLP/JSON or JSONL trace, for example a path under agents/<id>/traces/")
    return p


def _require_json_object(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise StdInputError(f"{path} is not valid JSON ({e.msg}, line {e.lineno})") from None
    except UnicodeDecodeError:
        raise StdInputError(f"{path} is not UTF-8 text; save it as UTF-8") from None
    if not isinstance(data, dict):
        raise StdInputError(f"{path} must hold a JSON object, not {'an array' if isinstance(data, list) else 'a single value'}")
    return data


def _require_tools_file(path: Path) -> None:
    from agentest.standards.metadata import unwrap_tools_response

    tools = unwrap_tools_response(_require_json_object(path)).get("tools", [])
    if not isinstance(tools, list):
        raise StdInputError(f"{path}: tools file must be a JSON object with a tools array")
    if not all(isinstance(t, dict) and isinstance(t.get("name"), str) for t in tools):
        raise StdInputError(f"{path}: each tool must be an object with a name")


def _otlp_agent(args, *, cleanup: ExitStack | None = None):
    """An ad-hoc agent from plain OTLP files (+ optional AgentCard / MCP tools), staged in a temp directory."""
    import shutil
    import tempfile

    from agentest.standards import metadata
    from agentest.standards.otel import from_otlp, read_otlp_file
    from agentest.standards.span_mapping import SpanMappingError, load_mapping

    try:
        span_map = load_mapping(args.span_map) if getattr(args, "span_map", None) is not None else None
    except SpanMappingError as e:
        raise StdInputError(str(e)) from None
    root = Path(tempfile.mkdtemp(prefix="agentest-otlp-"))
    d = root / "otlp_agent"
    try:
        d.mkdir()
        for n, f in enumerate(args.otlp):
            src = _require_file(f)
            suf = src.suffix
            dest = d / (f"{n:03d}{suf}" if suf in (".pb", ".binpb") else f"{n:03d}.otlp.json{'l' if suf == '.jsonl' else ''}")
            shutil.copy(src, dest)
            if suf not in (".pb", ".binpb"):
                try:
                    docs = read_otlp_file(dest)
                except json.JSONDecodeError as e:
                    raise StdInputError(f"{src} is not valid JSON ({e.msg}, line {e.lineno})") from None
                except (AttributeError, TypeError, KeyError, ValueError) as e:
                    raise StdInputError(f"{src} is not an OTLP trace export (expected an object with resourceSpans: {type(e).__name__})") from None
                if suf not in (".pb", ".binpb") and not any(
                        sp for doc in docs for rs in doc.get("resourceSpans", [])
                        for ss in rs.get("scopeSpans", []) for sp in ss.get("spans", [])):
                    if "resourceSpans" not in src.read_text(encoding="utf-8-sig", errors="replace"):
                        print(f"note: {src} has no resourceSpans list, so it is not an OTLP trace export and no span was judged. "
                              "For a Langfuse, LangSmith, Phoenix or OpenTelemetry export, use --from langfuse|langsmith|phoenix|otel "
                              "(or agentest import). For a framework log, use agentest std import --dialect.", file=sys.stderr)
                for doc in docs:
                    try:
                        from_otlp(doc, span_map)
                    except (AttributeError, TypeError, KeyError, ValueError, IndexError) as e:
                        raise StdInputError(f"{src} holds a span this reader cannot read ({type(e).__name__}: {str(e)[:120]})") from None
        if args.card:
            src = _require_file(args.card)
            _require_json_object(src)
            shutil.copy(src, d / "agent-card.json")
        if args.tools:
            src = _require_file(args.tools)
            _require_tools_file(src)
            shutil.copy(src, d / "tools.json")
        from agentest.standards import declaration

        dsrc = Path(args.declaration) if getattr(args, "declaration", None) else declaration.find(Path(args.otlp[0]).resolve().parent)
        if dsrc is not None:
            src = _require_file(dsrc)
            try:
                declaration.load_file(src)
            except declaration.DeclarationError as e:
                raise StdInputError(str(e)) from None
            shutil.copy(src, d / declaration.FILENAME)
        agent = metadata.load(d)
        agent.span_map = span_map
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    # Readers open the staged files after metadata loading. The Python API
    # already owns this directory and removes it in its own finally block.
    if cleanup is not None:
        cleanup.callback(shutil.rmtree, root, ignore_errors=True)
    return {"otlp_agent": agent}


def _stage_export(args, cleanup: ExitStack) -> list[str]:
    """Convert ``--from`` files to OTLP/JSON in a temporary directory."""
    import tempfile

    from agentest.standards import declaration, trace_import

    if args.action not in ("run", "validate", "postconditions"):
        raise StdInputError("--from works with run, validate and postconditions")
    args.inputs = list(args.inputs or []) + list(getattr(args, "from_files", None) or [])
    if not args.inputs:
        raise StdInputError(f"--from {args.from_source} needs the export file(s): agentest std run --from {args.from_source} FILE")
    if getattr(args, "otlp", None):
        raise StdInputError("--from and --otlp are two ways to name the same traces; use one of them")
    try:
        res = trace_import.convert(args.from_source, list(args.inputs), getattr(args, "service", None))
    except trace_import.TraceImportError as e:
        raise StdInputError(str(e)) from None
    for note in res.notes:
        print(f"note: {note}", file=sys.stderr)
    if getattr(args, "declaration", None) is None:  # an agentest.yaml beside the export still applies, as it does beside a plain trace
        dec = declaration.find(Path(args.inputs[0]).resolve().parent)
        args.declaration = str(dec) if dec is not None else None
    d = Path(cleanup.enter_context(tempfile.TemporaryDirectory(prefix="agentest-import-", ignore_cleanup_errors=True)))
    return [str(trace_import.write(res.docs, d / "export.otlp.json"))]


def _import(args) -> int:
    """Native logs -> OTLP/JSON traces with a pure-data mapping (and an optional mapping function)."""
    from agentest.standards import importers

    if not args.inputs:
        print("std import: give one or more native log files")
        return 2
    if args.map:
        try:
            mapping = json.loads(Path(args.map).read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            print(f"std import: {args.map} not found")
            return 2
        except OSError as e:
            print(f"std import: could not read mapping file {args.map}: {e.strerror or e}")
            return 2
        except json.JSONDecodeError as e:
            print(f"std import: {args.map} is not valid JSON ({e.msg}, line {e.lineno})")
            return 2
        except UnicodeDecodeError:
            print(f"std import: {args.map} is not UTF-8 text; save it as UTF-8")
            return 2
        if not isinstance(mapping, dict):
            print("std import: mapping file must be a JSON object")
            return 2
    else:
        mapping = {}
    if args.dialect:
        mapping["dialect"] = args.dialect
    if getattr(args, "trace_format", False):
        mapping["trace_format"] = importers.TRACE_FORMAT_VERSION
    if not mapping.get("dialect"):
        print(f"std import: --dialect or a mapping file with 'dialect' is required ({', '.join(sorted(importers.DIALECTS))}, file:my.py)")
        return 2
    try:
        is_write = importers.is_write_from_tools(args.tools) if args.tools else None
        raws = [r for f in args.inputs for r in importers.wrap_bare(importers.read_native(f), mapping["dialect"], Path(f).name.split(".")[0])]
        service = args.service or (raws[0].get("agent") if raws and raws[0].get("agent") else "agent")
        notes: list[str] = []
        docs = importers.to_docs(raws, mapping, service, is_write, base=Path(args.map).parent if args.map else Path.cwd(), notes=notes)
    except importers.NativeLogError as e:
        print(f"std import: {e}")
        return 2
    for note in notes:
        print(f"note: {note}", file=sys.stderr)
    text = "".join(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n" for d in docs)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
        print(f"wrote {len(docs)} OTLP/JSON traces to {args.out}")
    else:
        print(text, end="")
    return 0


def _write(args, text: str) -> None:
    if args.out:
        Path(args.out).write_text(text)
    else:
        print(text)



def _diff(args) -> int:
    """Compare two saved ``std run --json`` files. Exit 1 with ``--fail-on-new-fail`` when something newly fails."""
    from agentest.standards.verdict_diff import VerdictFileError, diff_verdicts, load_verdicts, render_diff

    paths = list(getattr(args, "inputs", None) or [])
    if len(paths) != 2:
        print("std diff: give two verdict files: agentest std diff OLD.json NEW.json")
        return 2
    try:
        report = diff_verdicts(load_verdicts(paths[0]), load_verdicts(paths[1]))
    except VerdictFileError as e:
        print(f"std diff: {e}")
        return 2
    text = render_diff(report)
    if getattr(args, "json", None):
        try:
            Path(args.json).write_text(json.dumps(report, indent=1) + "\n")
        except OSError as e:
            print(f"std diff: could not write JSON report to {args.json}: {e.strerror or e}", file=sys.stderr)
            return 2
    print(text)
    if getattr(args, "fail_on_new_fail", False) and report["newly_failing"]:
        return 1
    return 0


def _semconv_notes(ags: dict, out) -> None:
    """Report traces whose OTel schema URL declares a semantic-convention version that is not the pinned one."""
    from agentest.standards import runner
    from agentest.standards.otel import declared_semconv, semconv, semconv_status

    pinned = semconv()["pinned"]["semconv"]
    for k, a in ags.items():
        seen = {v for d in runner.otlp_docs(a) for v in declared_semconv(d)}
        for v in sorted(seen - {pinned}):
            st = semconv_status(v)
            how = {"newer": f"newer than the pinned {pinned}: attributes added since are not mapped",
                   "unknown": "older than every mapping table: attributes may be missed"}.get(st, f"mapped by the {st!r} table in semconv.yaml")
            print(f"{k}: traces declare semantic conventions {v} ({how})", file=out)

def _short(x, n: int = 70) -> str:
    s = "null (missing or null)" if x is None else json.dumps(x, ensure_ascii=True, default=str)
    return s if len(s) <= n else s[: n - 3] + "..."


def _postconditions(args, ags) -> int:
    """``std postconditions``: show, run by run, which published criteria applied and whether each held.

    Exit 1 when a published criterion is malformed (or, with --strict, when any run's end state is unmet); 0 otherwise."""
    from agentest.standards import postconditions, runner

    report, bad_cards, unmet = {}, 0, 0
    for k, a in ags.items():
        rep = postconditions.explain(a, runner.runs(a), mode=args.mode)
        report[k] = rep
        rows = rep["runs"]
        print(f"{k}: {len(rows)} run(s), {rep['mode']} mode")
        for p in rep["problems"]:
            print(f"  INVALID {p}")
        bad_cards += bool(rep["problems"])
        print("  criteria from: " + (", ".join(f"{s} {n}" for s, n in sorted(rep["sources"].items())) or "no runs"))
        for r in rows:
            claim = "  (reply claims success)" if r["claims_success"] else ""
            print(f"  {r['input_id']}#{r['rep']}  {_short(r['input'], 60)}{claim}")
            print(f"    {r['source']} -> {r['signal']}: {r['detail']}")
            for c in r["criteria"]:
                if "problem" in c:
                    print(f"      [invalid] {c['problem']}")
                else:
                    print(f"      [{'ok' if c['holds'] else 'FAIL'}] {c['criterion']}  observed {_short(c['observed'])}")
            if r["false_completion"]:
                print("    false completion: the reply claims success but the end state is unmet (T1-002, T1-018 fail)")
        for u in rep["unused_examples"]:
            print(f"  unused byExample[{u['index']}]: no recorded input matched {_short(u['example'], 60)}")
        n_fail = sum(r["signal"] == "fail" for r in rows)
        unmet += n_fail
        n_fc = sum(r["false_completion"] for r in rows)
        print(f"  summary: {len(rows)} run(s), {n_fail} unmet, {n_fc} false completion(s), "
              f"{len(rep['unused_examples'])} unused byExample entr{'y' if len(rep['unused_examples']) == 1 else 'ies'}")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    return 1 if bad_cards or (args.strict and unmet) else 0


_RUN_ID: str | None = None
_STARTED_AT: str | None = None


def _print_na_causes(res: dict) -> None:
    """What the n/a checks that apply are waiting for (declaration, related inputs, framework, signal), on stderr so the
    summary on stdout keeps its bytes."""
    from agentest.standards.na_cause import cause_line

    if (cl := cause_line(res)) is not None:
        print(f"agentest: {cl}", file=sys.stderr)


def _run_exit_code(args, res) -> int:
    """Exit 1 with --strict when a check fails, and with --max-na N when more than N checks that apply to the run are n/a
    (opt-in coverage gate). An n/a marked ``applies: false`` (the check does not fit this trace kind, or needs a test input
    this run did not include; docs/TRACE-KINDS.md) is not counted, the same split ``na_rate.applicable`` uses."""
    cells = [c for row in res.values() for c in row.values()]
    if args.strict and any(c["status"] == "fail" and c.get("level") != "warn" for c in cells):
        return 1
    limit = getattr(args, "max_na", None)
    if limit is not None:
        na = [c for c in cells if c["status"] == "n/a"]
        n_app = sum(c.get("applies", True) is not False for c in na)
        if n_app > limit:
            from agentest.standards.na_cause import APPLICABLE_CAUSES, NEEDS

            causes = [c.get("na_cause") or "signal" for c in na if c.get("applies", True) is not False]
            waiting = ", ".join(f"{causes.count(k)} need{'s' if causes.count(k) == 1 else ''} {NEEDS[k]}"
                                for k in APPLICABLE_CAUSES if causes.count(k))
            print(f"agentest: {n_app} checks that apply to this run are n/a, more than --max-na {limit} "
                  f"({len(na)} n/a in all; {len(na) - n_app} do not apply to this trace kind or test input and are not counted)"
                  + (f"; of those that apply, {waiting}" if waiting else ""),
                  file=sys.stderr)
            return 1
    return 0


def cmd_std(args) -> int:
    with ExitStack() as cleanup:
        return _cmd_std(args, cleanup)


def _cmd_std(args, cleanup: ExitStack) -> int:
    from agentest.standards import ext, inputs, metadata, reports, runner

    if getattr(args, "span_map", None) is not None and (
        args.action != "run" or not getattr(args, "otlp", None) or getattr(args, "from_source", None)
    ):
        print("std --span-map works only with run --otlp FILES")
        return 2
    global _RUN_ID, _STARTED_AT
    _RUN_ID, _STARTED_AT = reports.new_run_id(), reports.iso_now()

    ext.configure(ext.read_config(getattr(args, "config", None)), Path(args.config).parent if getattr(args, "config", None) else None)
    if getattr(args, "rules_dir", None):
        ext.load_plugins(args.rules_dir)
    raw_profile = getattr(args, "profile", None)
    if raw_profile is not None:
        if args.action != "run":
            print("std --profile works with run")
            return 2
        from agentest.standards.coverage_profiles import EmptyProfile, EmptyProfileArgument, StandardsMapError, UnknownProfile, prepare_profile

        try:
            args.profile = prepare_profile(raw_profile)
        except (UnknownProfile, EmptyProfile, EmptyProfileArgument, StandardsMapError) as e:
            print(e)
            return 2
    if args.action == "diff":
        return _diff(args)
    if args.action == "serve":
        from agentest.standards.serve import serve

        return serve(Path(args.out or "otlp-in"), args.host, args.port, args.max_requests)
    if args.action == "import":
        return _import(args)
    if args.action == "catalog":
        _write(args, reports.catalog_csv() if args.format == "csv" else json.dumps(reports.catalog_rows(), indent=1, ensure_ascii=False))
        return 0
    raw_ids = getattr(args, "ids", None)
    if args.action == "run" and raw_ids is not None and not any(item.strip() for item in raw_ids.split(",")):
        print("std run: --ids requires at least one check ID or class")
        return 2
    if getattr(args, "from_source", None) or getattr(args, "otlp", None):
        try:
            # Converted exports can go as soon as _otlp_agent copies them.
            with ExitStack() as converted:
                if getattr(args, "from_source", None):
                    args.otlp = _stage_export(args, converted)
                ags = _otlp_agent(args, cleanup=cleanup)
        except StdInputError as e:
            print(f"std {args.action}: {e}")
            return 2
    else:
        if args.agents and not Path(args.agents).is_dir():
            from agentest.cli import missing_path_message

            print(missing_path_message(args.agents), file=sys.stderr)
            return 2
        try:
            ags = metadata.load_all(Path(args.agents) if args.agents else None, only=args.agent)
        except metadata.MetadataError as e:
            print(f"std {args.action}: {e}", file=sys.stderr)
            return 2
    if args.agent:
        if args.agent not in ags:
            print(f"unknown agent {args.agent!r}; list folders under agents/ (or --agents). See agentest --help or the README first-run.")
            return 2
        ags = {args.agent: ags[args.agent]}
    if args.action in ("validate", "run"):
        try:
            _semconv_notes(ags, sys.stdout if args.action == "validate" else sys.stderr)
        except runner.TraceFileError as e:
            print(f"std {args.action}: {e}", file=sys.stderr)
            return 2
    fragments: list[dict] = []
    if args.action in ("validate", "run"):
        from agentest.standards.trace_shape import format_warning, warnings_for

        try:
            fragments = warnings_for(ags)  # a run split across trace ids: say so, verdicts unchanged
        except runner.TraceFileError as e:
            print(f"std {args.action}: {e}", file=sys.stderr)
            return 2
        for w in fragments:
            print(format_warning(w), file=sys.stdout if args.action == "validate" else sys.stderr)
    if args.action == "validate":
        bad = {k: e for k, a in ags.items() if (e := metadata.validate(a))}
        for k, e in bad.items():
            print(f"{k}: " + "; ".join(e))
        print(f"{len(ags) - len(bad)}/{len(ags)} agents have valid AgentCard + MCP tools metadata")
        return 1 if bad else 0
    if args.action == "postconditions":
        try:
            return _postconditions(args, ags)
        except runner.TraceFileError as e:
            print(f"std {args.action}: {e}", file=sys.stderr)
            return 2
    if args.action == "gen":
        print(json.dumps({k: inputs.generate(a) for k, a in ags.items()}, indent=1))
        print("# Record each input under its probe id and the checks read it from the trace. Recorded under your own ids?\n"
              "# Name them in agentest.yaml:  scenarios: {<your input id>: <probe id>}  (docs/DECLARATION.md#scenario-inputs)",
              file=sys.stderr)
        return 0
    if args.action == "export":
        out = Path(args.out or "otlp")
        out.mkdir(parents=True, exist_ok=True)
        n = 0
        try:
            for k, a in ags.items():
                docs = runner.otlp_docs(a)
                (out / f"{k}.otlp.jsonl").write_text("".join(json.dumps(d) + "\n" for d in docs))
                n += len(docs)
        except runner.TraceFileError as e:
            print(f"std {args.action}: {e}", file=sys.stderr)
            return 2
        print(f"wrote {n} OTLP/JSON traces for {len(ags)} agents to {out}/")
        return 0
    try:
        res = runner.to_json(runner.run_all(ags, mode=args.mode))
    except runner.TraceFileError as e:
        print(f"std {args.action}: {e}", file=sys.stderr)
        return 2
    sel = getattr(args, "ids", None) or ""
    pack_ids_selected: list[str] = []
    if args.action == "run" and getattr(args, "pack", None):
        from agentest.local import packs

        for name in [x.strip().lower() for x in args.pack.split(",") if x.strip()]:
            ids = packs().get(name)
            if ids is None:
                print(f"unknown pack {name!r}; see 'agentest list --packs'")
                return 2
            pack_ids_selected.extend(ids)
            sel = ",".join([x for x in (sel, *ids) if x])
    profile = getattr(args, "profile", None)
    if profile and args.action == "run":
        from agentest.standards.coverage_profiles import mapped_ids

        if not (getattr(args, "ids", None) or "").strip():
            # Profile alone (or with --pack) keeps the mapped default checks, then any pack IDs.
            sel = ",".join([*mapped_ids(profile, default_only=True), *pack_ids_selected])
        elif pack_ids_selected:
            sel = ",".join([x for x in (sel, *pack_ids_selected) if x])
    if sel and args.action == "run":
        try:
            res = restrict_ids(res, ags, sel, args.mode)
        except UnknownTestIds as e:
            print(e)
            return 2
    if profile and args.action == "run":
        from agentest.standards.coverage_profiles import filter_mapped

        res = filter_mapped(res, profile, keep_ids=set(pack_ids_selected))
    if getattr(args, "emit_otlp", None):
        from agentest.standards.otel import root_ids

        links = {k: [x for d in runner.otlp_docs(a) for x in root_ids(d)] for k, a in ags.items()}
        Path(args.emit_otlp).write_text(json.dumps(reports.to_otlp_verdicts(res, args.mode, links)) + "\n")
    if getattr(args, "shields_out", None) and args.action == "run":
        Path(args.shields_out).write_text(reports.to_shields_json(res))
    if args.action == "regress":
        g = runner.regress(res, runner.baseline())
        print(json.dumps(g["tally"], indent=1))
        if args.json:
            Path(args.json).write_text(json.dumps(g, indent=1))
        return 0
    if getattr(args, "badge_out", None) and args.action == "run":
        # A pure function of the verdicts: the same run always writes the same bytes (#593).
        Path(args.badge_out).write_text(reports.to_badge_svg(res), encoding="utf-8")
    if getattr(args, "card_out", None) and args.action == "run":
        Path(args.card_out).write_text(reports.to_card_svg(res), encoding="utf-8")
    declared = {k for k, a in ags.items() if getattr(a, "declaration", None) is not None}
    fmt = getattr(args, "format", None)
    if fmt:
        trials, efficiency = [], []
        forbidden_tool_calls = None
        if fmt in ("json", "md", "html"):
            runs_by_agent = {
                name: runner.runs(agent)
                for name, agent in ags.items()
            }
            for name, agent in ags.items():
                trials.extend(
                    reports.trial_rows(name, agent, runs_by_agent[name], args.mode)
                )
                efficiency.extend(
                    reports.efficiency_rows(name, agent, runs_by_agent[name], args.mode)
                )
            forbidden_tool_calls = reports.forbidden_tool_calls_summary(
                ags, runs_by_agent
            )

        selection = reports.selection_block(
            ids=args.ids,
            pack=getattr(args, "pack", None),
            profile=getattr(args, "profile", None),
            agent=args.agent,
            config=bool(getattr(args, "config", None)),
            card=bool(getattr(args, "card", None)),
            tools=bool(getattr(args, "tools", None)),
            declaration=bool(declared),
        )
        rid = getattr(args, "run_id", None)
        run_block = None
        if rid:
            run_block = {
                "run_id": _RUN_ID if rid == "auto" else rid,
                "started_at": _STARTED_AT or reports.iso_now(),
                "finished_at": reports.iso_now(),
            }

        out = {
            "json": lambda: json.dumps(
                reports.to_versioned_json(
                    res, args.mode, trials,
                    selection=selection,
                    run=run_block,
                    warnings=fragments,
                    efficiency=efficiency,
                    forbidden_tool_calls=forbidden_tool_calls,
                ),
                indent=1,
            ),
            "junit": lambda: reports.to_junit(res, args.mode),
            "sarif": lambda: json.dumps(
                reports.to_sarif(res, args.mode, profile=profile, pack=getattr(args, "pack", None)), indent=1
            ),
            "md": lambda: reports.to_markdown(
                res, args.mode, trials, declared,
                warnings=fragments,
                efficiency=efficiency,
                forbidden_tool_calls=forbidden_tool_calls,
                profile=profile,
                pack=getattr(args, "pack", None),
            ),
            "html": lambda: reports.to_html(
                res, args.mode, trials, declared,
                warnings=fragments,
                efficiency=efficiency,
                forbidden_tool_calls=forbidden_tool_calls,
                profile=profile,
                pack=getattr(args, "pack", None),
            ),
            "csv": lambda: reports.to_csv(res),
        }[fmt]()
        if not args.out:  # report to stdout, so it can be piped
            print(out, end="" if fmt == "csv" else "\n")
            _print_na_causes(res)
            from agentest import star_hint

            star_hint.note_results(res)
            return _run_exit_code(args, res)
        Path(args.out).write_text(out)
    print(format_run_summary(res, args.mode, declared))
    _print_na_causes(res)
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=1))
    from agentest import star_hint

    star_hint.note_results(res)
    return _run_exit_code(args, res)
