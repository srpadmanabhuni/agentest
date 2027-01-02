"""Public Python calls for the checks ``agentest std run`` already runs.

``run`` judges a trace file, an agent directory, or an in-memory OTLP document.
``record`` records tool calls and steps in-process into that same trace, then
``check`` runs those checks. ``assert_passes`` is the pytest assertion.
No extra package is required.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Passed through to run() by record() / Recorder.check(). `agent` is not here: on a recording it is
# the acting agent of a tool call, and the judged trace is the single otlp_agent `std run --otlp` uses.
_CHECK_KEYS = ("card", "tools", "ids", "profile", "mode", "strict", "config", "rules_dir")
_MODES = ("strict", "examples")


class RunError(ValueError):
    """The trace could not be judged. ``exit_code`` is 2, the same code the CLI returns for a bad input."""

    exit_code = 2


@dataclass(frozen=True)
class Verdict:
    """One check on one agent: the ``status`` and ``detail`` ``agentest std run --json`` writes."""

    id: str
    status: str
    detail: str
    agent: str


@dataclass(frozen=True)
class Result:
    """Verdicts from one ``run`` call, in the same shape as ``agentest std run --json``."""

    verdicts: dict[str, dict[str, dict[str, str]]]
    mode: str = "examples"
    strict: bool = False
    selection: dict | None = field(default=None, compare=False, repr=False)
    _efficiency: list[dict] = field(default_factory=list, compare=False, repr=False)
    forbidden_tool_calls: dict | None = field(default=None, compare=False, repr=False)

    def to_document(self, *, run: dict | None = None) -> dict:
        """The agentest.verdicts/1 document for these verdicts, the same document as ``agentest std run --format json``.

        It validates against verdicts.schema.json (docs/INTEROP.md). Pass ``run`` (``{"run_id", "started_at",
        "finished_at"}``) to carry run identity. The document includes recorded Efficiency metrics when available.
        Trials are produced by the CLI.
        """
        from agentest.standards.reports import to_versioned_json

        return to_versioned_json(
            self.verdicts,
            self.mode,
            selection=self.selection,
            run=run,
            efficiency=self._efficiency,
            forbidden_tool_calls=self.forbidden_tool_calls,
        )

    @property
    def exit_code(self) -> int:
        """0, or 1 when ``strict`` is true and any non-warning check failed. Same rule as ``agentest std run --strict``."""
        failed = any(
            cell["status"] == "fail" and cell.get("level") != "warn"
            for row in self.verdicts.values()
            for cell in row.values()
        )
        return 1 if self.strict and failed else 0

    @property
    def checks(self) -> tuple[Verdict, ...]:
        return tuple(
            Verdict(test_id, cell["status"], cell.get("detail", ""), agent)
            for agent, row in self.verdicts.items()
            for test_id, cell in row.items()
        )

    def __iter__(self):
        return iter(self.checks)

    def __getitem__(self, test_id: str) -> Verdict:
        hits = [check for check in self.checks if check.id == test_id]
        if not hits:
            raise KeyError(test_id)
        if len({check.agent for check in hits}) > 1:
            raise KeyError(f"{test_id} is in several agents; use result.verdicts[agent][{test_id!r}]")
        return hits[0]

    def __str__(self) -> str:
        """The summary lines ``agentest std run`` prints for these verdicts."""
        from agentest.standards.cli import format_run_summary

        return format_run_summary(self.verdicts, self.mode)


def _ids_arg(ids: str | Sequence[str] | None) -> str | None:
    if ids is None:
        return None
    if isinstance(ids, str):
        return ids or None
    text = ",".join(part.strip() for part in (str(item) for item in ids) if part.strip())
    return text or None


def _id_list(ids: str | Sequence[str] | None) -> list[str] | None:
    from agentest.standards.aliases import resolve_alias

    text = _ids_arg(ids)
    if text is None:
        return None
    return [resolve_alias(part.strip()) for part in text.split(",") if part.strip()]


def _configure(config: str | os.PathLike[str] | None, rules_dir: str | os.PathLike[str] | None) -> None:
    """Apply config the way ``agentest std`` does, including an empty config (it clears a previous one)."""
    from agentest.standards import ext

    ext.configure(ext.read_config(config), Path(config).parent if config else None)
    if rules_dir:
        ext.load_plugins(rules_dir)


def _as_json_file(value: Any, tmp: Path, name: str) -> str | None:
    if value is None:
        return None
    if isinstance(value, (str, os.PathLike)):
        return str(value)
    if isinstance(value, dict):
        dest = tmp / name
        dest.write_text(json.dumps(value), encoding="utf-8")
        return str(dest)
    raise RunError(f"{name} must be a path or a JSON object")


def _select_agent(ags: dict, agent: str | None) -> dict:
    if agent is None:
        return ags
    if agent not in ags:
        raise RunError(
            f"unknown agent {agent!r}; list folders under agents/ (or --agents). See agentest --help or the README first-run."
        )
    return {agent: ags[agent]}


def _stage_files(paths: Sequence[Path], card: str | None, tools: str | None) -> tuple[dict, list[Path]]:
    from types import SimpleNamespace

    from agentest.standards.cli import StdInputError, _otlp_agent

    args = SimpleNamespace(otlp=[str(p) for p in paths], card=card, tools=tools)
    try:
        ags = _otlp_agent(args)
    except StdInputError as e:
        raise RunError(str(e)) from e
    staged = [next(iter(ags.values())).dir.parent]
    return ags, staged


def _write_docs(docs: Sequence[Mapping], tmp: Path) -> Path:
    dest = tmp / "traces.otlp.jsonl"
    dest.write_text("".join(json.dumps(doc, ensure_ascii=False) + "\n" for doc in docs), encoding="utf-8")
    return dest


def _documents(trace: Any) -> list[dict] | None:
    """OTLP documents held in memory, or None when ``trace`` is a path or a list of paths."""
    from agentest.standards.emit import TraceBuilder

    if isinstance(trace, Recorder):
        return [trace.otlp()]
    if isinstance(trace, TraceBuilder):
        return [trace.build()]
    if isinstance(trace, dict):
        if "resourceSpans" not in trace:
            raise RunError("expected an OTLP trace (a document with resourceSpans) or a path to one")
        return [trace]
    if isinstance(trace, (list, tuple)):
        if not trace:
            raise RunError("expected at least one trace")
        if all(isinstance(item, dict) for item in trace):
            if any("resourceSpans" not in item for item in trace):
                raise RunError("expected OTLP trace documents (resourceSpans)")
            return list(trace)
        if all(isinstance(item, (str, os.PathLike)) and not isinstance(item, bytes) for item in trace):
            return None
        raise RunError("expected a list of trace paths or a list of OTLP documents")
    return None


def _load(trace: Any, card: str | None, tools: str | None, agent: str | None, tmp: Path) -> tuple[dict, list[Path]]:
    from agentest.standards.metadata import _is_agent_dir, load, load_all

    docs = _documents(trace)
    if docs is not None:
        ags, staged = _stage_files([_write_docs(docs, tmp)], card, tools)
        try:
            return _select_agent(ags, agent), staged
        except Exception:
            for folder in staged:
                shutil.rmtree(folder, ignore_errors=True)
            raise
    paths = [Path(item) for item in trace] if isinstance(trace, (list, tuple)) else [Path(trace)]
    if len(paths) == 1 and paths[0].is_dir():
        path = paths[0]
        if _is_agent_dir(path):
            return _select_agent({path.name: load(path)}, agent), []
        if any(child.is_dir() and _is_agent_dir(child) for child in path.iterdir()):
            return _select_agent(load_all(path), agent), []
        raise RunError(f"{path} is not a trace file or an agent directory")
    missing = [path for path in paths if not path.is_file()]
    if missing:
        raise RunError(
            f"{missing[0]} is not a file; pass an existing OTLP/JSON or JSONL trace, "
            "for example a path under agents/<id>/traces/"
        )
    ags, staged = _stage_files(paths, card, tools)
    return _select_agent(ags, agent), staged


def _judge(ags: dict, mode: str, ids: str | None, profile: str | None = None) -> dict:
    from agentest.standards import runner
    from agentest.standards.cli import UnknownTestIds, restrict_ids
    from agentest.standards.coverage_profiles import (
        EmptyProfile,
        EmptyProfileArgument,
        StandardsMapError,
        UnknownProfile,
        filter_mapped,
        mapped_ids,
        prepare_profile,
    )

    canon = None
    if profile is not None:
        try:
            canon = prepare_profile(profile)
        except (UnknownProfile, EmptyProfile, EmptyProfileArgument, StandardsMapError) as e:
            raise RunError(str(e)) from e
        if not ids:
            ids = ",".join(mapped_ids(canon, default_only=True))
    res = runner.to_json(runner.run_all(ags, mode=mode))
    if ids:
        try:
            res = restrict_ids(res, ags, ids, mode)
        except UnknownTestIds as e:
            raise RunError(str(e)) from e
    if canon:
        res = filter_mapped(res, canon)
    return res


def run(
    trace_or_path: str | os.PathLike[str] | Mapping | Sequence[Any] | Recorder,
    *,
    card: str | os.PathLike[str] | dict | None = None,
    tools: str | os.PathLike[str] | dict | None = None,
    ids: str | Sequence[str] | None = None,
    profile: str | None = None,
    mode: str = "examples",
    strict: bool = False,
    agent: str | None = None,
    config: str | os.PathLike[str] | None = None,
    rules_dir: str | os.PathLike[str] | None = None,
) -> Result:
    """Judge traces the same way ``agentest std run`` does.

    ``trace_or_path`` is an OTLP file (or a list of them), an agent directory, a directory
    of agent directories, an OTLP document, or a :class:`Recorder` from :func:`record`.
    A file is staged like ``--otlp`` (the agent name in the verdicts is ``otlp_agent``).
    An agent directory uses that directory's name, the same name ``--agent`` prints.
    ``card`` and ``tools`` are the optional AgentCard and MCP tools list (a path or the JSON object).
    ``ids`` uses the ``--ids`` selection. ``profile`` uses the ``--profile`` coverage profile. ``mode`` is ``examples`` (the default) or ``strict``.
    ``strict=True`` does not change a verdict; it sets :attr:`Result.exit_code` to 1 when any non-warning check failed.
    ``config`` and ``rules_dir`` apply to the process, the same way the CLI flags do.
    Unusable input raises :class:`RunError` (CLI exit 2). This function does not print and does not exit.
    """
    from agentest.standards.reports import efficiency_rows, selection_block
    from agentest.standards.runner import runs

    if mode not in _MODES:
        raise RunError("mode must be 'strict' or 'examples'")
    _configure(config, rules_dir)
    id_text = _ids_arg(ids)
    staged: list[Path] = []
    try:
        with tempfile.TemporaryDirectory(prefix="agentest-api-") as tmp:
            tmp_path = Path(tmp)
            card_path = _as_json_file(card, tmp_path, "agent-card.json")
            tools_path = _as_json_file(tools, tmp_path, "tools.json")
            ags, staged = _load(trace_or_path, card_path, tools_path, agent, tmp_path)
            verdicts = _judge(ags, mode, id_text, profile)
            from agentest.standards import reports, runner

            efficiency = [
                row for name, a in ags.items()
                for row in efficiency_rows(name, a, runs(a), mode)
            ]
            runs_by_agent = {name: runner.runs(a) for name, a in ags.items()}
            forbidden_tool_calls = reports.forbidden_tool_calls_summary(ags, runs_by_agent)
            declared = any(getattr(a, "declaration", None) is not None for a in ags.values())
    finally:
        for folder in staged:
            shutil.rmtree(folder, ignore_errors=True)
    sel = selection_block(ids=id_text, profile=profile, agent=agent, config=config is not None, card=card is not None, tools=tools is not None,
                          declaration=declared)
    return Result(
        verdicts,
        mode,
        strict,
        sel,
        _efficiency=efficiency,
        forbidden_tool_calls=forbidden_tool_calls,
    )


def assert_passes(result: Result, ids: str | Sequence[str] | None = None) -> None:
    """Raise ``AssertionError`` unless the run passes.

    With no ``ids``, any non-warning ``fail`` fails the assertion; ``n/a`` and
    ``level == "warn"`` failures do not (the same rule as
    ``agentest std run --strict``). With ``ids``, each named check must be
    ``pass``.
    """
    wanted = _id_list(ids)
    if wanted is None:
        bad = [
            Verdict(test_id, cell["status"], cell.get("detail", ""), agent)
            for agent, row in result.verdicts.items()
            for test_id, cell in row.items()
            if cell["status"] == "fail" and cell.get("level") != "warn"
        ]
        missing: list[str] = []
    else:
        bad = []
        missing = []
        for test_id in wanted:
            hits = [check for check in result.checks if check.id == test_id]
            if not hits:
                missing.append(test_id)
            bad.extend(check for check in hits if check.status != "pass")
    if not missing and not bad:
        return
    lines = ["checks that did not pass:"]
    lines.extend(f"{test_id}: missing" for test_id in missing)
    lines.extend(f"{check.agent} {check.id}: {check.status}: {check.detail}" for check in bad)
    raise AssertionError("\n".join(lines))


class CheckFailure(AssertionError):
    """Raised by :func:`assert_checks`. ``failures`` holds one :class:`Verdict` per check that did not pass."""

    def __init__(self, message: str, failures: tuple[Verdict, ...] = ()) -> None:
        super().__init__(message)
        self.failures = failures


def _what(test_id: str) -> str:
    """The one-line description of a check (what it asserts), or '' for an id with none."""
    from agentest.standards.rules import RULES

    row = RULES.get(test_id)
    if row:
        return str(row[0])
    from agentest.standards.packs import pack_rules

    row = pack_rules().get(test_id)
    return str(row[0]) if row else ""


def _label(trace: Any) -> str:
    if isinstance(trace, (str, os.PathLike)):
        return str(trace)
    if isinstance(trace, (list, tuple)) and trace and all(isinstance(t, (str, os.PathLike)) for t in trace):
        return ", ".join(str(t) for t in trace)
    if isinstance(trace, Recorder):
        return "recorded run"
    return "in-memory trace"


def assert_checks(
    trace: Any,
    ids: str | Sequence[str],
    *,
    card: str | os.PathLike[str] | dict | None = None,
    tools: str | os.PathLike[str] | dict | None = None,
    mode: str | None = None,
    agent: str | None = None,
    allow_na: bool = False,
    label: str | None = None,
    config: str | os.PathLike[str] | None = None,
    rules_dir: str | os.PathLike[str] | None = None,
) -> Result:
    """Raise :class:`CheckFailure` unless every named check is ``pass`` on the trace; return the :class:`Result`.

    ``trace`` is anything :func:`run` takes (a trace file or agent directory, an OTLP document, a :class:`Recorder`),
    an object with an ``agentest_run_args()`` method (the pytest plugin's ``agentest_trace`` fixture), or a
    :class:`Result` already in hand. ``ids`` is the ``--ids`` selection, for example ``["T1-018", "T4-003"]``;
    a class such as ``"T4"`` selects every default check of that class. A check that reports ``n/a`` did not
    run on this trace (no signal), which is not a pass: it fails the assertion unless ``allow_na=True``.

    The message names each check that did not pass, what the check asserts, and the evidence it found.
    """
    __tracebackhide__ = True
    if isinstance(trace, Result):
        result, where = trace, label or "result"
        wanted = set(_id_list(ids) or ())
        absent = sorted(wanted - {c.id for c in result.checks})
        if absent:
            raise CheckFailure(f"agentest: not in the result: {', '.join(absent)}", ())
        result = Result(
            {a: {i: c for i, c in row.items() if i in wanted} for a, row in result.verdicts.items()},
            result.mode,
            result.strict,
            result.selection,
            _efficiency=result._efficiency,
            forbidden_tool_calls=result.forbidden_tool_calls,
        )
    else:
        given = {"card": card, "tools": tools, "mode": mode, "agent": agent, "config": config, "rules_dir": rules_dir}
        override = {k: v for k, v in given.items() if v is not None}
        if hasattr(trace, "agentest_run_args"):
            base = dict(trace.agentest_run_args())
            source = base.pop("trace")
        else:
            base, source = (dict(trace._defaults) if isinstance(trace, Recorder) else {}), trace
        opts = {**base, **override}
        where = label or opts.pop("label", None) or _label(source)
        opts.pop("label", None)
        result = run(source, ids=ids, **opts)
    order = {test_id: n for n, test_id in enumerate(_id_list(ids) or ())}  # report in the order the caller named them
    listed = sorted(result.checks, key=lambda c: order.get(c.id, len(order)))
    cells = [c for c in listed if c.status != "pass" and not (allow_na and c.status == "n/a")]
    if not cells:
        return result
    many = len({c.agent for c in result.checks}) > 1
    ran = len(result.checks)
    lines = [f"agentest: {len(cells)} of {ran} check{'s' if ran != 1 else ''} did not pass on {where}", ""]
    for c in cells:
        name = {"fail": "FAIL", "n/a": "N/A "}.get(c.status, c.status.upper())
        lines.append(f"  {name}  {c.id}" + (f"  [{c.agent}]" if many else ""))
        what = _what(c.id)
        if what:
            lines.append(f"        asserts:  {what if len(what) <= 160 else what[:157].rstrip() + '...'}")
        evidence = c.detail or "(no detail)"
        if c.status == "n/a":
            evidence += "  (n/a is not a pass: the check had no signal on this trace; allow_na=True accepts that)"
        lines.append(f"        evidence: {evidence}")
        lines.append("")
    passed = [c.id for c in listed if c.status == "pass"]
    if passed:
        lines.append("  passed: " + ", ".join(passed))
    raise CheckFailure("\n".join(lines).rstrip(), tuple(cells))


class Recorder:
    """Tool calls and steps recorded as one OTLP trace. ``check`` runs the same checks as :func:`run`."""

    def __init__(self, service: str, input_text: str | None = None, defaults: dict | None = None, **trace: Any) -> None:
        from agentest.standards.emit import TraceBuilder

        self._builder = TraceBuilder(service, input_text=input_text, **trace)
        self._defaults = dict(defaults or {})
        self._cached: dict | None = None

    def _drop(self) -> None:
        self._cached = None

    def tool(
        self,
        name: str,
        arguments: dict | None = None,
        result: Any = None,
        error: bool = False,
        call_id: str = "",
        agent: str = "",
        reason: str = "",
        **extra: Any,
    ) -> str:
        """Record one tool call (an ``execute_tool`` span)."""
        self._drop()
        return self._builder.tool(name, arguments, result, error, call_id, agent, reason, **extra)

    def step(self, text: str = "", **extra: Any) -> str:
        """Record one agent step (a model reply on the trace)."""
        self._drop()
        return self._builder.chat(text, **extra)

    def answer(self, text: str) -> None:
        """Record the run's final answer."""
        self._drop()
        self._builder.answer(text)

    def agent(self, name: str, source: str = "") -> str:
        """Record an agent invocation. ``source`` is the agent that handed off."""
        self._drop()
        return self._builder.agent(name, source)

    def approval(self, action: str, granted: bool, form: str = "span", **kw: Any) -> None:
        self._drop()
        self._builder.approval(action, granted, form, **kw)

    def final_state(self, state: Any) -> None:
        self._drop()
        self._builder.final_state(state)

    def error(self, message: str) -> None:
        self._drop()
        self._builder.error(message)

    def otlp(self) -> dict:
        """The OTLP/JSON document ``agentest std run --otlp`` reads."""
        if self._cached is None:
            self._cached = self._builder.build()
        return self._cached

    def write(self, path: str | os.PathLike[str], append: bool = True) -> Path:
        """Write the trace as ``.otlp.jsonl`` (one line) or ``.json``."""
        dest = Path(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(self.otlp(), ensure_ascii=False)
        if dest.suffix == ".jsonl":
            with dest.open("a" if append else "w", encoding="utf-8") as handle:
                handle.write(line + "\n")
        else:
            dest.write_text(line + "\n", encoding="utf-8")
        return dest

    def check(self, **kwargs: Any) -> Result:
        """Run the checks on this recording. Keyword arguments override those given to :func:`record`."""
        opts = {**self._defaults, **kwargs}
        return run(self.otlp(), **opts)


class record:
    """Record tool calls and steps, then run the same checks.

    As a context manager, call :meth:`Recorder.check` (or :func:`run`) when the block ends.
    As a decorator, the wrapped function takes the recorder as its first argument.
    After the function returns, the checks run and the :class:`Result` is ``function.result``.

    ``card``, ``tools``, ``ids``, ``mode``, ``strict``, ``config`` and ``rules_dir`` are forwarded
    to :meth:`Recorder.check`. Other keywords are trace fields (``input_id``, ``start_ns``, and
    root attributes with dots written as ``__``). Verdicts use the agent name ``otlp_agent``,
    the same name ``agentest std run --otlp`` prints.
    """

    def __init__(self, service: str, input_text: str | None = None, **kwargs: Any) -> None:
        self.service = service
        self.input_text = input_text
        self._defaults = {key: kwargs.pop(key) for key in list(kwargs) if key in _CHECK_KEYS}
        self._trace = kwargs

    def __enter__(self) -> Recorder:
        return Recorder(self.service, self.input_text, self._defaults, **self._trace)

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False

    def __call__(self, fn):
        import functools

        def wrapped(*args, **kwargs):
            wrapped.result = None
            with self as rec:
                out = fn(rec, *args, **kwargs)
            wrapped.result = rec.check()
            return out

        wrapped.result = None
        return functools.update_wrapper(wrapped, fn)
