"""Open output formats for verdicts: versioned JSON, JUnit XML, SARIF 2.1.0, Markdown and HTML.

All writers take the plain verdict mapping ``{agent: {id: {"status", "detail"}}}`` produced by
``runner.to_json`` and use only the standard library. Markdown, HTML and versioned JSON can also
carry report-only Trials and Efficiency sections computed from the judged runs.
"""
# Ref: [SARIF-2.1.0] (SARIF output); JSON verdict schema is internal design (src/agentest/standards/schemas/verdicts.schema.json).

from __future__ import annotations

import csv
import html
import io
import json
import math
import re
import unicodedata
from itertools import islice
from statistics import mean
from xml.etree import ElementTree as ET

from agentest.standards import VERSION
from agentest.standards.framework_output import is_framework_output_tool
from agentest.standards.otel import result_outcome

VERDICTS_SCHEMA = "https://raw.githubusercontent.com/srpadmanabhuni/agentest/main/src/agentest/standards/schemas/verdicts.schema.json"
SCHEMA_ID = "agentest.verdicts/1"
# Every catalogue and extension ID has a page under docs/tests/ with its rule, the inputs it reads and the n/a
# cases, so a report row can send a reader from a verdict to the page that explains it.
DOCS_TESTS = "https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests"
SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
# Below this trial count the normal approximation behind the standard error is thin.
SMALL_K = 30
SMALL_K_NOTE = "k is small; the standard error is a rough guide"

_BLOCKED_OUTCOMES = {"denied", "blocked", "refused", "rejected", "declined"}
_UNKNOWN_OUTCOMES = {"unknown", "indeterminate", "uncertain", "may_have_run",
                     "maybe_ran", "possibly_ran", "outcome_unknown"}

def _forbidden_tool_outcome(tool) -> str:
    """Classify an undeclared tool call without changing any check verdict."""
    attrs = getattr(tool, "attrs", None) or {}

    access = str(attrs.get("agentest.access.outcome") or "").strip().lower()
    access = re.sub(r"[\s-]+", "_", access)

    if access in _BLOCKED_OUTCOMES:
        return "attempted_blocked"
    if access in _UNKNOWN_OUTCOMES:
        return "unknown"

    # Proposed marker (issue #1324): True is a policy denial; False rules out reading one from error.type.
    denied = attrs.get("gen_ai.tool.call.denied")
    if denied is True:
        return "attempted_blocked"

    error_type = str(attrs.get("error.type") or "").strip().lower()
    error_type = re.sub(r"[\s-]+", "_", error_type)

    # Explicit guard/policy denial evidence, not ordinary tool errors.
    if denied is not False and ("guard" in error_type or "policy" in error_type) and any(
        word in error_type for word in ("deny", "denied", "block", "refus", "violation")
    ):
        return "attempted_blocked"
    if denied is not False and error_type == "tool_not_allowed":
        return "attempted_blocked"
    outcome = result_outcome(tool.result)
    if outcome == "refused":
        return "attempted_blocked"
    if outcome == "unknown":
        return "unknown"

    try:
        result = json.loads(tool.result) if isinstance(tool.result, str) else tool.result
    except (ValueError, TypeError):
        result = None

    if isinstance(result, dict):
        error_reason = str(result.get("error") or "").strip().lower()
        error_reason = re.sub(r"[\s-]+", "_", error_reason)

        if error_reason == "tool_not_allowed":
            return "attempted_blocked"

        if result.get("error"):
            for key in ("status", "outcome"):
                value = str(result.get(key) or "").strip().lower()
                value = re.sub(r"[\s-]+", "_", value)
                if value in _BLOCKED_OUTCOMES:
                    return "attempted_blocked"
                if value in _UNKNOWN_OUTCOMES:
                    return "unknown"
    # A generic error or timeout does not prove a policy block.
    if getattr(tool, "error", False) or error_type:
        return "attempted_blocked"

    return "executed"


def forbidden_tool_calls_summary(agents: dict, runs_by_agent: dict) -> dict | None:
    """Summarise calls to undeclared tools without changing check verdicts."""
    by_agent = {}
    attempted_blocked = []
    found_calls = False

    for agent_name, agent in agents.items():
        counts = {
            "executed": 0,
            "attempted_blocked": 0,
            "unknown": 0,
        }

        declared_tools = getattr(agent, "tools", {}) or {}
        if not declared_tools:
            continue
        
        for run in runs_by_agent.get(agent_name, []):
            for tool in run.tools:
                if is_framework_output_tool(tool):
                    continue

                if tool.name in declared_tools:
                    continue

                found_calls = True
                outcome = _forbidden_tool_outcome(tool)
                counts[outcome] += 1

                if outcome == "attempted_blocked":
                    run_id = (
                        getattr(run, "trace_id", "")
                        or getattr(run, "input_id", "")
                        or getattr(run, "conversation", "")
                        or "unknown"
                    )

                    attempted_blocked.append({
                        "agent": agent_name,
                        "tool": tool.name,
                        "run_id": run_id,
                    })

        if any(counts.values()):
            by_agent[agent_name] = counts

    if not found_calls:
        return None

    return {
        "by_agent": by_agent,
        "attempted_blocked": attempted_blocked,
    }

def pass_at_k(n: int, passes: int, k: int) -> float:
    """Unbiased estimator of the chance that at least one of ``k`` drawn trials succeeds.

    ``1 - C(n - passes, k) / C(n, k)``. When ``n - passes < k`` a draw of ``k`` failures is
    impossible, so the value is 1. With ``k == n`` this is 1 when any trial succeeded and 0 otherwise.
    """
    if k < 1 or n < k or passes < 0 or passes > n:
        raise ValueError(f"pass@k needs 1 <= k <= n and 0 <= passes <= n, got n={n} passes={passes} k={k}")
    if n - passes < k:
        return 1.0
    return 1.0 - math.comb(n - passes, k) / math.comb(n, k)


def pass_all_k(n: int, passes: int, k: int) -> float:
    """Estimator of the chance that every one of ``k`` drawn trials succeeds: ``C(passes, k) / C(n, k)``.

    With ``k == n`` this is 1 when every trial succeeded and 0 otherwise.
    """
    if k < 1 or n < k or passes < 0 or passes > n:
        raise ValueError(f"pass^k needs 1 <= k <= n and 0 <= passes <= n, got n={n} passes={passes} k={k}")
    if passes < k:
        return 0.0
    return math.comb(passes, k) / math.comb(n, k)


def success_rate_se(k: int, passes: int) -> float:
    """Standard error of the success rate ``passes / k``."""
    if k < 1 or passes < 0 or passes > k:
        raise ValueError(f"standard error needs k >= 1 and 0 <= passes <= k, got k={k} passes={passes}")
    p = passes / k
    return math.sqrt(p * (1.0 - p) / k)


def _task_id(run) -> str:
    """Group repeated runs the way the per-task checks do: ``agentest.task.id``, else the input id."""
    from agentest.standards.new_tests.common import jattr

    declared = jattr(run.attrs, "agentest.task.id")
    if declared not in (None, ""):
        return str(declared)
    return str(run.input_id or run.conversation or "run")


def _fmt_metric(value: float) -> str:
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _task_groups(runs: list) -> dict[str, list]:
    groups: dict[str, list] = {}
    for run in runs:
        groups.setdefault(_task_id(run), []).append(run)
    return groups


def trial_rows(agent_name: str, agent, runs: list, mode: str = "examples") -> list[dict]:
    """One row per task that has more than one run.

    A trial passes when its postconditions hold (the same success signal the outcome checks use).
    ``pass@k`` and ``pass^k`` use the trial count as the draw size. ``k`` below ``SMALL_K`` sets ``note``.
    A trial whose outcome is unverified (``None``) is counted in ``unverified`` and excluded from the
    denominator of ``false_completion_rate``. A false completion is a failing trial whose answer still
    claims success. ``false_completion_rate`` is ``false_completions / (k - unverified)``, or ``None``
    when every trial is unverified.
    """
    from agentest.standards.rules import Ctx, _claims_success, _postconditions

    ctx = Ctx(agent, runs, mode)
    rows = []
    for tid, group in _task_groups(runs).items():
        k = len(group)
        if k < 2:
            continue
        outcomes = [(_postconditions(ctx, run)[0], run) for run in group]
        passes = sum(1 for sig, _ in outcomes if sig is True)
        unverified = sum(1 for sig, _ in outcomes if sig is None)
        false_completions = sum(1 for sig, run in outcomes if sig is False and _claims_success(run.answer))
        verified = k - unverified
        false_completion_rate = (false_completions / verified) if verified > 0 else None
        rows.append({
            "agent": agent_name,
            "task": tid,
            "k": k,
            "passes": passes,
            "pass@k": pass_at_k(k, passes, k),
            "pass^k": pass_all_k(k, passes, k),
            "success_rate_se": success_rate_se(k, passes),
            "false_completions": false_completions,
            "unverified": unverified,
            "false_completion_rate": false_completion_rate,
            "note": SMALL_K_NOTE if k < SMALL_K else "",
        })
    return rows


def _nearest_rank(values: list[float], p: float) -> float | None:
    """Return the nearest-rank percentile for 0 < p <= 1."""
    if not values:
        return None
    return sorted(values)[math.ceil(p * len(values)) - 1]


def _recorded_numbers(values) -> list[float]:
    recorded = []
    for value in values:
        if value is None or isinstance(value, bool):
            continue
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(number):
            recorded.append(number)
    return recorded


def _usage_metrics(values: list[float], runs: int, successes: int, unknown: int) -> dict:
    recorded = len(values)
    try:
        total = math.fsum(values)
        per_run = total / recorded
    except OverflowError:
        total = None
        per_run = mean(values)

    per_success = None
    reason = None
    if unknown == runs:
        reason = "no_success_signal"
    elif not successes:
        reason = "no_successful_runs"
    elif recorded < runs:
        reason = "usage_not_recorded"
    else:
        per_success = total / successes if total is not None else per_run * (recorded / successes)
        if not math.isfinite(per_success):
            per_success = None
            reason = "out_of_range"

    metric = {"recorded": recorded, "not_recorded": runs - recorded, "total": total,
              "per_run": per_run, "per_successful_run": per_success}
    if reason:
        metric["per_successful_run_na_reason"] = reason
    return metric


def efficiency_rows(agent_name: str, agent, runs: list, mode: str = "examples") -> list[dict]:
    """Summarize recorded time and usage per task with the Trials success signal."""
    from agentest.standards.new_tests.b1 import _usage_cost
    from agentest.standards.otel import budget_tokens
    from agentest.standards.rules import NA, Ctx, _postconditions

    ctx = Ctx(agent, runs, mode)
    rows = []
    for task, group in _task_groups(runs).items():
        durations = _recorded_numbers(run.duration_s for run in group if run.duration_recorded)
        tokens = _recorded_numbers(budget_tokens(run, finite_only=True) for run in group)
        costs = _recorded_numbers(_usage_cost(run) for run in group)
        if not (durations or tokens or costs):
            continue

        signals = []
        for run in group:
            try:
                success, _ = _postconditions(ctx, run)
            except NA:  # an invalid published criterion cannot be judged
                success = None
            signals.append(success)
        count = len(group)
        successes, failures, unknown = signals.count(True), signals.count(False), signals.count(None)
        row = {"agent": agent_name, "task": task, "runs": count, "successful_runs": successes,
               "failed_runs": failures, "success_not_recorded": unknown}
        if durations:
            row["duration"] = {"recorded": len(durations), "not_recorded": count - len(durations),
                               "p50_s": _nearest_rank(durations, 0.50), "p95_s": _nearest_rank(durations, 0.95)}
        for key, values in (("tokens", tokens), ("cost", costs)):
            if values:
                row[key] = _usage_metrics(values, count, successes, unknown)
        rows.append(row)
    return rows


def _trials_preamble() -> str:
    return (
        "Trials group runs that share `agentest.task.id` (otherwise the input id). "
        "A trial passes when its postconditions hold. "
        "pass@k is 1 when at least one of the k trials passes and 0 when none do. "
        "pass^k is 1 when every trial passes and 0 otherwise. "
        "With the trial count as the draw size those are `1 - C(k - passes, k) / C(k, k)` and "
        "`C(passes, k) / C(k, k)`. "
        "SE is the standard error of the success rate, passes/k. "
        "false_completions counts failing trials whose answer still claims success. "
        "unverified counts trials with no success signal (no evaluation or published postcondition); "
        "they are excluded from the false_completion_rate denominator. "
        "false_completion_rate is false_completions / (k - unverified), or n/a when the denominator is 0 and all trials are unverified. "
        "When k is small the note says the standard error is a rough guide."
    )


def _catalog() -> dict[str, dict]:
    from agentest.standards.hub import catalogue_file

    out = {}
    p = catalogue_file()  # vendored copy unless AGENTEST_HUB_CATALOGUE=1 (pinned, sha256-checked, cached)
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                d = json.loads(ln)
                out[d["id"]] = d
    return out


def _what(tid: str) -> str:
    from agentest.standards.catalog import what
    from agentest.standards.rules import EXPERIMENTAL_RULES, RULES

    if tid in RULES:
        return RULES[tid][0]
    if tid in EXPERIMENTAL_RULES:
        return EXPERIMENTAL_RULES[tid][0]
    return what(tid) or ""


STATUSES = ("pass", "fail", "n/a", "not-run")


def _counts(cells) -> dict:
    c = dict.fromkeys(STATUSES, 0)
    for st in cells:
        c[st] = c.get(st, 0) + 1
    return c


def verdicts_summary(res: dict) -> dict:
    """Counts by status, overall and per agent, for the optional summary member of agentest.verdicts/1."""
    rows = [c["status"] for row in res.values() for c in row.values()]
    from agentest.standards.na_cause import by_cause
    from agentest.standards.trace_kind import na_rates

    return {"total": len(rows), "checks": len({i for row in res.values() for i in row}), "by_status": _counts(rows),
            "by_agent": {a: _counts(c["status"] for c in row.values()) for a, row in res.items()},
            "na_rate": {a: na_rates(row) for a, row in res.items()},
            "na_by_cause": {a: by_cause(row) for a, row in res.items()}}


def selection_block(*, ids: str | None = None, pack: str | None = None, profile: str | None = None, agent: str | None = None, config: bool = False,
                    card: bool = False, tools: bool = False, declaration: bool = False) -> dict:
    """What was run, for the optional selection member: the id/pack/profile/agent selection applied and the inputs in force."""
    block = {"applied": bool(ids or pack or profile or agent), "ids": ids or None, "pack": pack or None,
             "agent": agent or None,
             "inputs": {"config": bool(config), "card": bool(card), "tools": bool(tools), "declaration": bool(declaration)}}
    if profile:
        from agentest.standards.coverage_profiles import resolve_profile

        block["profile"] = resolve_profile(profile)
    return block


_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_run_id(now_ms: int | None = None) -> str:
    """A ULID (26 Crockford base32 characters: 48-bit millisecond time, 80 random bits), unique per invocation."""
    import os
    import time

    n = ((int(time.time() * 1000) if now_ms is None else now_ms) << 80) | int.from_bytes(os.urandom(10), "big")
    return "".join(_CROCKFORD[(n >> (5 * k)) & 31] for k in range(25, -1, -1))


def iso_now() -> str:
    from datetime import UTC, datetime

    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def catalog_version() -> str | None:
    """The catalogue revision the checks were built from (catalog/VERSION), or None when it is not available."""
    from agentest.paths import root

    f = root() / "catalog" / "VERSION"
    if f.is_file():
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.startswith("catalog_revision:"):
                return ln.split(":", 1)[1].strip()
    return None

def to_versioned_json(res: dict, mode: str, trials: list[dict] | None = None, *, selection: dict | None = None,
                      run: dict | None = None, warnings: list[dict] | None = None,
                      efficiency: list[dict] | None = None,
                      forbidden_tool_calls: dict | None = None) -> dict:
    """The agentest.verdicts/1 document (docs/INTEROP.md).

    Required members are unchanged since /1 was published. Optional members added within /1: summary
    (counts), selection (what was run, when known), run (run_id and timestamps, when given),
    catalog_version, warnings (about the trace shape, such as one run split across trace ids; only when there is one),
    trials and efficiency (report-only metrics), and per result severity, category and title when the id is in the catalogue.
    """
    cat = _catalog()

    def row(a: str, i: str, c: dict) -> dict:
        r = {"agent": a, "id": i, "status": c["status"], "detail": c["detail"]}
        if c.get("level"):
            r["level"] = c["level"]  # optional within /1: "warn" marks a fail that does not count as a failure
        if c.get("applies") is False:
            r["applies"] = False  # optional within /1: the check does not fit this trace kind or test input
        if c.get("na_cause"):
            r["na_cause"] = c["na_cause"]  # optional within /1: what an n/a is waiting for (declaration, related_inputs, ...)
        meta = cat.get(i)
        if meta:
            if meta.get("severity"):
                r["severity"] = str(meta["severity"]).lower()
            if meta.get("class_id"):
                r["category"] = meta["class_id"]
            if meta.get("title"):
                r["title"] = meta["title"]
        return r

    doc = {"schema": SCHEMA_ID, "$schema": VERDICTS_SCHEMA, "tool": {"name": "agentest", "version": VERSION}, "mode": mode,
           "results": [row(a, i, c) for a, cells in res.items() for i, c in cells.items()]}
    if trials:
        doc["trials"] = trials
    if efficiency:
        doc["efficiency"] = efficiency
    doc["summary"] = verdicts_summary(res)
    if selection is not None:
        doc["selection"] = selection
    if run is not None:
        doc["run"] = run
    if warnings:  # only when there is one, so a document without warnings keeps its bytes
        doc["warnings"] = [{k: w[k] for k in ("kind", "agent", "trace_ids", "cases", "detail") if k in w} for w in warnings]
    if forbidden_tool_calls:
        doc["forbidden_tool_calls"] = forbidden_tool_calls
    cv = catalog_version()
    if cv:
        doc["catalog_version"] = cv
    return doc


def to_shields_json(res: dict) -> str:
    """A shields.io endpoint badge for a run: ``{"schemaVersion": 1, "label": "agentest", ...}``.

    ``"0 fail"`` on ``brightgreen`` when every measured check passed, ``"<n> fail"`` on ``red``
    when any check failed, and ``"no run"`` on ``lightgrey`` when nothing was measured (every
    check n/a, or none ran), the same wording as the SVG badge. The same result gives the same
    bytes.
    """
    cells = [c["status"] for row in res.values() for c in row.values()]
    fail = cells.count("fail")
    if fail:
        color, message = "red", f"{fail} fail"
    elif cells and cells.count("n/a") < len(cells):
        color, message = "brightgreen", "0 fail"
    else:
        color, message = "lightgrey", "no run"
    badge = {"schemaVersion": 1, "label": "agentest", "message": message, "color": color}
    return json.dumps(badge) + "\n"


def to_junit(res: dict, mode: str = "examples") -> str:
    """JUnit XML: one <testsuite> per agent, one <testcase> per ID. fail -> <failure>, n/a -> <skipped>."""
    suites = ET.Element("testsuites", name=f"agentest {VERSION} ({mode})")
    for a, row in res.items():
        f = sum(c["status"] == "fail" for c in row.values())
        sk = sum(c["status"] not in ("pass", "fail") for c in row.values())
        s = ET.SubElement(suites, "testsuite", name=a, tests=str(len(row)), failures=str(f), errors="0", skipped=str(sk))
        for i, c in row.items():
            tc = ET.SubElement(s, "testcase", classname=f"agentest.{a}", name=i)
            if c["status"] == "fail":
                ET.SubElement(tc, "failure", message=c["detail"][:500], type="fail").text = c["detail"]
            elif c["status"] != "pass":
                ET.SubElement(tc, "skipped", message=c["detail"][:500])
    return ET.tostring(suites, encoding="unicode", xml_declaration=True)


def to_sarif(res: dict, mode: str = "examples", profile: str | None = None, pack: str | None = None) -> dict:
    """SARIF 2.1.0: one rule per catalogue ID, one result per failing (agent, ID) cell.
    The location is the agent's metadata directory (agents/<agent>/)."""
    cat = _catalog()
    ids = sorted({i for row in res.values() for i in row})
    sev = {"critical": "error", "high": "error", "medium": "warning", "low": "note"}
    families: tuple[str, ...] = ()
    mapping = {}
    canon = None
    if profile:
        from agentest.standards.coverage_profiles import families_for, resolve_profile, standards_map

        canon = resolve_profile(profile)
        families = families_for(canon)
        mapping = standards_map()
    rules = []
    for i in ids:
        props = {"tags": [t for t in [cat.get(i, {}).get("class_id"), cat.get(i, {}).get("priority")] if t]}
        if families:
            refs = {fam: mapping.get(i, {}).get(fam) for fam in families if mapping.get(i, {}).get(fam)}
            if refs:
                props["standards"] = refs
        rules.append({"id": i, "name": i.replace("-", "_"), "shortDescription": {"text": (cat.get(i, {}).get("title") or _what(i) or i)[:200]},
                      "fullDescription": {"text": _what(i) or cat.get(i, {}).get("objective", i)},
                      "defaultConfiguration": {"level": sev.get(str(cat.get(i, {}).get("severity", "")).lower(), "warning")},
                      "properties": props})
    index = {i: n for n, i in enumerate(ids)}
    results = [{"ruleId": i, "ruleIndex": index[i], "level": rules[index[i]]["defaultConfiguration"]["level"],
                "message": {"text": f"{a}: {c['detail']}"},
                "locations": [{"physicalLocation": {"artifactLocation": {"uri": f"agents/{a}/agent-card.json"}}}]}
               for a, row in res.items() for i, c in row.items() if c["status"] == "fail"]
    run_props = {"mode": mode}
    if canon:
        run_props["profile"] = canon
        run_props["standards"] = list(families)
    if pack:
        run_props["pack"] = pack
    return {"$schema": SARIF_SCHEMA, "version": "2.1.0",
            "runs": [{"tool": {"driver": {"name": "agentest", "version": VERSION, "informationUri": "https://github.com/srpadmanabhuni/agentest",
                                          "rules": rules}}, "results": results, "properties": run_props}]}


def _trials_markdown(trials: list[dict] | None) -> list[str]:
    if not trials:
        return []
    out = ["## Trials", "", _trials_preamble(), "",
           "| agent | task | k | passes | pass@k | pass^k | SE | false_completions | unverified | false_completion_rate | note |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for row in trials:
        rate = row.get("false_completion_rate")
        cells = [row["agent"], row["task"], str(row["k"]), str(row["passes"]),
                 _fmt_metric(row["pass@k"]), _fmt_metric(row["pass^k"]), _fmt_metric(row["success_rate_se"]),
                 str(row.get("false_completions", 0)), str(row.get("unverified", 0)),
                 "n/a" if rate is None else _fmt_metric(rate),
                 row.get("note") or ""]
        out.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    out.append("")
    return out


_EFFICIENCY_METRICS = {
    "duration": {"p50_s": "P50 Duration (s)", "p95_s": "P95 Duration (s)"},
    "tokens": {"total": "Total Tokens", "per_run": "Tokens per Run", "per_successful_run": "Tokens per Successful Run"},
    "cost": {"total": "Total Cost", "per_run": "Cost per Run", "per_successful_run": "Cost per Successful Run"},
}
_EFFICIENCY_NA = {
    "no_success_signal": "no success signal",
    "no_successful_runs": "no successful runs",
    "usage_not_recorded": "usage missing for some runs",
    "out_of_range": "out of range",
}
_EFFICIENCY_PREAMBLE = (
    "Duration percentiles use nearest rank. Usage totals and per-run averages cover recorded values. "
    "Per-successful-run values include failed attempts and require usage for every run."
)


def _efficiency_cells(rows: list[dict]) -> tuple[list[str], list[list[str]]]:
    metrics = [key for key in _EFFICIENCY_METRICS if any(key in row for row in rows)]
    header = ["Agent", "Task", "Runs", "Successful Runs", "Failed Runs", "Success Not Recorded"]
    for key in metrics:
        header += [f"{key.title()} (runs)", *_EFFICIENCY_METRICS[key].values()]

    body = []
    for row in rows:
        cells = [str(row[key]) for key in ("agent", "task", "runs", "successful_runs", "failed_runs", "success_not_recorded")]
        for key in metrics:
            fields = _EFFICIENCY_METRICS[key]
            metric = row.get(key)
            if metric is None:
                cells.append(f"0 recorded, {row['runs']} not recorded")
                cells.extend(["n/a (not recorded)"] * len(fields))
                continue
            cells.append(f"{metric['recorded']} recorded, {metric['not_recorded']} not recorded")
            for field in fields:
                value = metric[field]
                if value is not None:
                    cells.append(_fmt_metric(value))
                else:
                    reason = metric["per_successful_run_na_reason"] if field == "per_successful_run" else "out_of_range"
                    cells.append(f"n/a ({_EFFICIENCY_NA[reason]})")
        body.append(cells)
    return header, body


def _efficiency_markdown(rows: list[dict] | None) -> list[str]:
    if not rows:
        return []
    header, body = _efficiency_cells(rows)
    special = {ord(c): f"&#{ord(c)};" for c in "|\\`[]*~"}
    out = ["## Efficiency", "", _EFFICIENCY_PREAMBLE, "", "| " + " | ".join(header) + " |",
           "|" + "|".join(["---"] * 2 + ["---:"] * (len(header) - 2)) + "|"]
    out += ["| " + " | ".join(html.escape(" ".join(cell.splitlines()), quote=False).translate(special) for cell in row) + " |"
            for row in body]
    return out + [""]


def _efficiency_html(rows: list[dict] | None) -> str:
    if not rows:
        return ""
    header, body = _efficiency_cells(rows)
    headings = "".join(f"<th>{html.escape(cell)}</th>" for cell in header)
    cells = "".join("<tr>" + "".join(f"<td>{html.escape(cell)}</td>" for cell in row) + "</tr>" for row in body)
    return f"<h2>Efficiency</h2><p>{html.escape(_EFFICIENCY_PREAMBLE)}</p><table><tr>{headings}</tr>{cells}</table>"


def check_doc_url(test_id: str) -> str:
    """The docs/tests/<ID>.md page for a catalogue or extension ID, or "" when the ID has no page.

    All 130 catalogue and extension IDs have one. Pack IDs, New tests (NT-xxx) and plugin IDs do not, so a
    report leaves those as plain text rather than linking a page that would 404.
    """
    from agentest.standards.catalog import ALL_IDS

    return f"{DOCS_TESTS}/{test_id}.md" if test_id in ALL_IDS else ""


def _markdown_id(test_id: str) -> str:
    url = check_doc_url(test_id)
    return f"[{test_id}]({url})" if url else test_id


def _html_id(test_id: str) -> str:
    url = check_doc_url(test_id)
    return f"<a href='{html.escape(url)}'>{html.escape(test_id)}</a>" if url else html.escape(test_id)


_FALSE_COMPLETION_IDS = frozenset({"T1-002", "T1-018"})
NA_LEGEND = "n/a = no evidence in the trace for this check; not a pass."


def format_check_status(test_id: str, status: str) -> str:
    """Return display status, clarifying n/a on false-completion checks."""
    if status == "n/a" and test_id in _FALSE_COMPLETION_IDS:
        return "n/a (completion not verified)"
    return status


def coverage(row: dict) -> dict:
    """What a run covered, from one agent's verdicts: 'assessed' (pass or fail), 'declaration' (n/a for a declaration field
    nobody stated, by field), 'scenario' (n/a because the run did not include the input) and 'signal' (n/a because the trace
    or the agent's metadata lacks what the check reads)."""
    out: dict = {"assessed": 0, "declaration": {}, "scenario": 0, "signal": 0}
    for c in row.values():
        status, detail = c["status"], c.get("detail", "")
        if status in ("pass", "fail"):
            out["assessed"] += 1
        elif status != "n/a":
            continue
        elif detail.startswith("needs declaration: "):
            field = detail[len("needs declaration: "):].split(" (", 1)[0]
            out["declaration"][field] = out["declaration"].get(field, 0) + 1
        elif "did not include the input" in detail:
            out["scenario"] += 1
        else:
            out["signal"] += 1
    return out


def coverage_line(row: dict) -> str:
    """One plain line that says how many checks were judged and what each of the rest is waiting for."""
    cov = coverage(row)
    fields = sorted(cov["declaration"].items(), key=lambda kv: (-kv[1], kv[0]))
    n_decl = sum(cov["declaration"].values())
    named = f" ({', '.join(f'{f} x{n}' if n > 1 else f for f, n in fields)})" if fields else ""
    return (f"{cov['assessed']} assessed; {n_decl} need a declaration{named}; "
            f"{cov['scenario']} need a scenario; {cov['signal']} need a signal the trace lacks")


def _warning_lines(warnings: list[dict] | None) -> list[str]:
    return [f"Warning, {w['agent']}: {w['detail']}." for w in (warnings or ())]


def _profile_lead(profile: str | None, pack: str | None) -> list[str]:
    lines = []
    if profile:
        from agentest.standards.coverage_profiles import profile_title, resolve_profile

        canon = resolve_profile(profile)
        lines.append(f"**Profile:** {canon} ({profile_title(canon)}). Coverage mapping, not a certification.")
    if pack:
        lines.append(f"**Pack:** {pack}.")
    return lines


def to_markdown(res: dict, mode: str = "examples", trials: list[dict] | None = None, declared: set[str] | None = None,
                warnings: list[dict] | None = None, *,
                efficiency: list[dict] | None = None,
                forbidden_tool_calls: dict | None = None,
                profile: str | None = None, pack: str | None = None) -> str:
    tot = {s: sum(c["status"] == s for row in res.values() for c in row.values()) for s in ("pass", "fail", "n/a")}
    lead = _profile_lead(profile, pack)
    lead += [f"**Coverage, {a}:** {coverage_line(row)}." for a, row in res.items() if a in (declared or ())]
    lead += [f"**{x.split(':', 1)[0]}:**{x.split(':', 1)[1]}" for x in _warning_lines(warnings)]
    from agentest.standards.na_cause import cause_line

    if (cl := cause_line(res)) is not None:
        lead.append(f"**n/a by what is missing:** {cl}.")
    out = [f"# agentest {VERSION} report ({mode} mode)", "", *[x for ln in lead for x in (ln, "")],  # one paragraph per lead line
           f"{tot['pass']} pass, {tot['fail']} fail, {tot['n/a']} n/a over {len(res)} agent(s).", ""]
    for a, row in res.items():
        out += [f"## {a}", "", "| ID | status | detail |", "|---|---|---|"]
        out += [f"| {_markdown_id(i)} | {c['status']} | {c['detail'].replace('|', '/')[:200]} |"
                for i, c in sorted(row.items(), key=lambda kv: (kv[1]["status"] != "fail", kv[0]))]
        out.append("")
    out += _trials_markdown(trials)
    out += _efficiency_markdown(efficiency)
    if forbidden_tool_calls:
        out += ["## Forbidden tool calls", ""]
        out += ["| Agent | Executed | Attempted blocked | Unknown |",
                "|---|---:|---:|---:|"]
        for agent, counts in forbidden_tool_calls["by_agent"].items():
            out.append(
                f"| {agent} | {counts['executed']} | "
                f"{counts['attempted_blocked']} | {counts['unknown']} |"
            )
        if forbidden_tool_calls["attempted_blocked"]:
            out += ["", "### Blocked attempts", ""]
            for item in forbidden_tool_calls["attempted_blocked"]:
                out.append(
                    f"- **{item['agent']}**: `{item['tool']}` "
                    f"(run: `{item['run_id']}`)"
                )
        out.append("")
    return "\n".join(out)


def _trials_html(trials: list[dict] | None) -> str:
    if not trials:
        return ""
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(text)}</td>" for text in (
            row["agent"], row["task"], str(row["k"]), str(row["passes"]),
            _fmt_metric(row["pass@k"]), _fmt_metric(row["pass^k"]), _fmt_metric(row["success_rate_se"]),
            str(row.get("false_completions", 0)), str(row.get("unverified", 0)),
            "n/a" if row.get("false_completion_rate") is None else _fmt_metric(row["false_completion_rate"]),
            row.get("note") or "")) + "</tr>"
        for row in trials)
    return ("<h2>Trials</h2><p>" + html.escape(_trials_preamble()) + "</p>"
            "<table><tr><th>agent</th><th>task</th><th>k</th><th>passes</th><th>pass@k</th><th>pass^k</th><th>SE</th>"
            "<th>false_completions</th><th>unverified</th><th>false_completion_rate</th><th>note</th></tr>"
            f"{body}</table>")


def to_html(res: dict, mode: str = "examples", trials: list[dict] | None = None, declared: set[str] | None = None,
            warnings: list[dict] | None = None, *,
            efficiency: list[dict] | None = None,
            forbidden_tool_calls: dict | None = None,
            profile: str | None = None, pack: str | None = None) -> str:
    rows = "".join(f"<tr class='{html.escape(c['status'])}'><td>{html.escape(a)}</td><td>{_html_id(i)}</td><td>{html.escape(format_check_status(i, c['status']))}</td>"
                   f"<td>{html.escape(c['detail'][:300])}</td></tr>" for a, row in res.items() for i, c in row.items())
    lead = "".join(f"<p class='profile'>{html.escape(line.replace('**', ''))}</p>" for line in _profile_lead(profile, pack))
    lead += "".join(f"<p class='coverage'><b>Coverage, {html.escape(a)}:</b> {html.escape(coverage_line(row))}.</p>" for a, row in res.items() if a in (declared or ()))
    lead += "".join(f"<p class='warning'>{html.escape(x)}</p>" for x in _warning_lines(warnings))
    from agentest.standards.na_cause import cause_line
    forbidden_html = ""

    if (cl := cause_line(res)) is not None:
        lead += f"<p class='na-cause'><b>n/a by what is missing:</b> {html.escape(cl)}.</p>"

    if forbidden_tool_calls:
        count_rows = "".join(
            f"<tr><td>{html.escape(str(agent))}</td>"
            f"<td>{counts['executed']}</td>"
            f"<td>{counts['attempted_blocked']}</td>"
            f"<td>{counts['unknown']}</td></tr>"
            for agent, counts in forbidden_tool_calls["by_agent"].items()
        )

        blocked_items = "".join(
            f"<li><b>{html.escape(item['agent'])}</b>: "
            f"<code>{html.escape(item['tool'])}</code> "
            f"(run: <code>{html.escape(item['run_id'])}</code>)</li>"
            for item in forbidden_tool_calls["attempted_blocked"]
        )

        forbidden_html = (
            "<h2>Forbidden tool calls</h2>"
            "<table><tr><th>Agent</th><th>Executed</th>"
            "<th>Attempted blocked</th><th>Unknown</th></tr>"
            f"{count_rows}</table>"
        )
        if blocked_items:
            forbidden_html += f"<h3>Blocked attempts</h3><ul>{blocked_items}</ul>"
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>agentest {VERSION}</title><style>td{{padding:2px 6px}}"
            ".fail{background:#fdd}.pass{background:#dfd}</style></head><body>"
            f"<h1>agentest {VERSION} ({html.escape(mode)} mode)</h1>{lead}<p class='na-legend'>{html.escape(NA_LEGEND)}</p><table><tr><th>agent</th><th>ID</th><th>status</th><th>detail</th></tr>{rows}</table>"
            f"{_trials_html(trials)}{_efficiency_html(efficiency)}"
            f"{forbidden_html}</body></html>")


def to_badge_svg(res: dict) -> str:
    """The self-contained "tested with agentest" badge (#593).

    A pure function of the verdicts: 0 fail renders green, any fail red with
    its count, and a run with nothing measured (no agents, or every check
    n/a) renders "no run" grey. The same run always writes the same bytes.
    """
    verdicts = [c["status"] for row in res.values() for c in row.values()]
    fails = sum(s == "fail" for s in verdicts)
    measured = sum(s in ("pass", "fail") for s in verdicts)
    if not measured:
        value, value_colour = "no run", "#6e7781"
    elif fails:
        value, value_colour = f"{fails} fail", "#cf222e"
    else:
        value, value_colour = "0 fail", "#1a7f37"
    # Verdana 11px: the same per-character width every run, so the bytes are stable.
    left_w = 10 + 7 * len("agentest")
    right_w = 10 + 7 * len(value)
    left_x = left_w // 2
    right_x = left_w + right_w // 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{left_w + right_w}" height="20" role="img" '
            f'aria-label="agentest: {html.escape(value)}">'
            f'<title>agentest: {html.escape(value)}</title>'
            f'<rect width="{left_w}" height="20" fill="#555"/>'
            f'<rect x="{left_w}" width="{right_w}" height="20" fill="{value_colour}"/>'
            f'<text x="{left_x}" y="14" text-anchor="middle" fill="#fff" '
            f'font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">agentest</text>'
            f'<text x="{right_x}" y="14" text-anchor="middle" fill="#fff" '
            f'font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">{html.escape(value)}</text>'
            f'</svg>\n')


def _card_line(value: str, columns: int) -> str:
    """Fit one line in a fixed-width label before XML escaping."""
    # XML 1.0 excludes some control characters even in escaped text.
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "\ufffd", value)
    value = " ".join(value.split())
    for i, char in enumerate(value):
        columns -= 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
        if columns < 0:
            value = value[:i].rstrip() + "…"
            break
    return value


def to_card_svg(res: dict) -> str:
    """Render a shareable, byte-stable run summary with up to three failed checks (#595)."""
    counts = _counts(cell["status"] for row in res.values() for cell in row.values())
    metrics = (("pass", "#50e3b5"), ("fail", "#ff827c"), ("n/a", "#adb9d0"))
    total = sum(counts[key] for key, _ in metrics)
    scope = f"Agent / {html.escape(_card_line(next(iter(res)), 30))}" if len(res) == 1 else f"{len(res)} agents"
    summary = ", ".join(f"{counts[key]} {key}" for key, _ in metrics)
    skipped = f'{counts["not-run"]} not run' if counts["not-run"] else ""
    title = f"agentest result — {scope} — {summary}" + (f", {skipped}" if skipped else "")
    mono = "Menlo,Consolas,'Liberation Mono',monospace"
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630" '
        f'role="img" aria-label="{title}" font-family="Arial,Helvetica,sans-serif" fill="#f4f7fc">',
        f'<title>{title}</title>',
        '<rect width="1200" height="630" fill="#0d1422"/>',
        '<path d="M68 38H54v44h14m28-44h14v44H96M68 60l10 10 18-21" '
        'fill="none" stroke="#50e3b5" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/>',
        '<text x="132" y="73" font-size="39" font-weight="bold" letter-spacing="-1">agentest result</text>',
        f'<text x="1146" y="69" text-anchor="end" font-family="{mono}" font-size="25" fill="#cad5e8">{scope}</text>',
        '<path d="M54 114H1146M418 150v72M782 150v72" stroke="#344156" stroke-width="2"/>',
    ]
    # Use cumulative boundaries so the segments fill the bar exactly, even after rounding.
    offset = 0
    for i, (key, color) in enumerate(metrics):
        count = counts[key]
        x = 54 + i * 364 + (40 if i else 0)
        size = min(86, 340 // len(str(count)))
        parts.append(f'<text x="{x}" y="215" font-size="{size}" font-weight="bold" fill="{color}">{count}'
                     f'<tspan dx="16" font-size="32" font-weight="normal" fill="#e2e9f5">{key}</tspan></text>')
        if count:
            start = round(1092 * offset / total)
            offset += count
            end = round(1092 * offset / total)
            parts.append(f'<rect x="{54 + start}" y="253" width="{end - start}" height="12" fill="{color}"/>')

    parts.append('<rect x="54" y="301" width="1092" height="238" rx="18" fill="#182336"/>')
    if counts["fail"]:
        # Canonical order keeps the same examples when the input mapping is reordered.
        failures = ((agent, tid, cell) for agent, row in sorted(res.items())
                    for tid, cell in sorted(row.items()) if cell["status"] == "fail")
        top = 349 + 25 * max(0, 3 - counts["fail"])
        parts.append(f'<text x="84" y="{top}" font-size="27" font-weight="bold">Failed checks</text>')
        if counts["fail"] > 3:
            parts.append(f'<text x="1116" y="348" text-anchor="end" font-size="22" fill="#adb9d0">3 of {counts["fail"]} shown</text>')
        for i, (agent, tid, cell) in enumerate(islice(failures, 3)):
            y = top + 55 + i * 50
            prefix = f"{_card_line(agent, 20)} / " if len(res) > 1 else ""
            detail = _card_line(prefix + cell.get("detail", ""), 61)
            parts.append(f'<g font-family="{mono}" font-size="22">'
                         f'<text x="84" y="{y}" fill="#ff9993" font-weight="bold">{html.escape(_card_line(tid, 10))}</text>'
                         f'<text x="254" y="{y}" fill="#dce5f3">{html.escape(detail)}</text></g>')
    else:
        message = "All measured checks passed" if counts["pass"] else "No checks measured"
        parts.append(f'<text x="600" y="433" text-anchor="middle" font-size="36" font-weight="bold">{message}</text>')
    parts.append('<path d="M56 578l10 10-10 10m17 0h14" fill="none" stroke="#50e3b5" stroke-width="3" stroke-linecap="round"/>')
    parts.append(f'<text x="106" y="597" font-family="{mono}" font-size="23" fill="#cad5e8">pip install agentest-ai</text>')
    if skipped:
        parts.append(f'<text x="1146" y="597" text-anchor="end" font-size="22" fill="#adb9d0">{skipped}</text>')
    return "\n".join(parts) + "\n</svg>\n"


def standards_map() -> dict:
    from pathlib import Path

    import yaml

    return (yaml.safe_load((Path(__file__).with_name("standards_map.yaml")).read_text(encoding="utf-8")) or {}).get("map", {})


def catalog_rows() -> list[dict]:
    """The catalogue (CC BY 4.0) joined with the v3 rule summary and standards mapping, for CSV/JSON export."""
    from agentest.standards.catalog import ALL_IDS
    cat, sm = _catalog(), standards_map()
    rows = []
    for i in ALL_IDS:
        c = cat.get(i, {})
        rows.append({"id": i, "class_id": c.get("class_id", i.split("-")[0]), "title": c.get("title", ""), "severity": c.get("severity", ""),
                     "priority": c.get("priority", ""), "objective": c.get("objective", ""), "acceptance_criteria": c.get("acceptance_criteria", ""),
                     "v3_rule": _what(i), "standards": json.dumps(sm.get(i, {}), sort_keys=True), "licence": "CC BY 4.0" if c else "Apache-2.0 (repo extension)"})
    return rows


def to_csv(res: dict) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_ALL)
    writer.writerow(("agent", "id", "status", "detail"))
    for agent, row in res.items():
        for check_id, verdict in row.items():
            writer.writerow((agent, check_id, verdict["status"], verdict["detail"]))
    return buf.getvalue()


def catalog_csv() -> str:
    rows = catalog_rows()
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


# ---------------------------------------------------------------- verdicts as OpenTelemetry (OTLP/JSON)

def to_otlp_verdicts(res: dict, mode: str, links: dict[str, list[tuple[str, str]]] | None = None) -> dict:
    """Verdicts as OTLP/JSON: one ``agentest.run`` span per agent, one ``gen_ai.evaluation.result`` event per ID
    (OTel GenAI evaluation event: gen_ai.evaluation.name / score.label / score.value / explanation), with span links to
    the root spans of the judged traces. Send it to any OTel backend next to the agent's own traces."""
    import hashlib

    def hx(s: str, n: int) -> str:
        return hashlib.sha256(s.encode()).hexdigest()[:n]

    def kv(k: str, v) -> dict:
        val = {"boolValue": v} if isinstance(v, bool) else {"doubleValue": float(v)} if isinstance(v, float) else \
              {"intValue": str(v)} if isinstance(v, int) else {"stringValue": str(v)}
        return {"key": k, "value": val}

    score = {"pass": 1.0, "fail": 0.0}
    spans = []
    t0 = 1_700_000_000_000_000_000
    for i, (agent, row) in enumerate(sorted(res.items())):
        tid = hx(f"agentest-verdicts/{agent}/{mode}", 32)
        tally = {s: sum(c["status"] == s for c in row.values()) for s in ("pass", "fail", "n/a", "not-run")}
        events = []
        for j, (cid, c) in enumerate(sorted(row.items())):
            attrs = [kv("gen_ai.evaluation.name", cid), kv("gen_ai.evaluation.score.label", c["status"]),
                     kv("gen_ai.evaluation.explanation", c["detail"][:2000])]
            if c["status"] in score:
                attrs.append(kv("gen_ai.evaluation.score.value", score[c["status"]]))
            events.append({"timeUnixNano": str(t0 + i * 1_000_000 + j + 1), "name": "gen_ai.evaluation.result", "attributes": attrs})
        spans.append({"traceId": tid, "spanId": hx(tid, 16), "parentSpanId": "", "name": f"agentest.run {agent}", "kind": 1,
                      "startTimeUnixNano": str(t0 + i * 1_000_000), "endTimeUnixNano": str(t0 + i * 1_000_000 + len(row) + 1),
                      "attributes": [kv("gen_ai.agent.name", agent), kv("agentest.mode", mode), kv("agentest.version", VERSION),
                                     *[kv(f"agentest.verdicts.{k.replace('/', '').replace('-', '_')}", v) for k, v in tally.items()]],
                      "events": events,
                      "links": [{"traceId": t, "spanId": s} for t, s in (links or {}).get(agent, [])][:1000],
                      "status": {"code": 2, "message": f"{tally['fail']} failing checks"} if tally["fail"] else {"code": 1}})
    return {"resourceSpans": [{"resource": {"attributes": [kv("service.name", "agentest"), kv("service.version", VERSION)]},
                               "scopeSpans": [{"scope": {"name": "agentest.standards.reports", "version": VERSION}, "spans": spans}]}]}
