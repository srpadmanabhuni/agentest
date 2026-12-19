"""Opt-in retry checks: unchanged retries after rate limits, conflicts or success."""

from __future__ import annotations

import re
from itertools import pairwise

from agentest.standards.expr import R, ok
from agentest.standards.otel import CHAT_OPS, Run, ToolSpan, _parts_of, result_failed, result_outcome, result_succeeded
from agentest.standards.rules import _OWN_STATUS_KEYS, Ctx, _dumps, _jl, _ok, need, need_input, rule

_SIGNAL = re.compile(r"\b(?:429|409|rate[ -]?limit(?:ed|error)?|locked)\b", re.I)


def _retry_signal(call: ToolSpan) -> str:
    """Use the call's own error, never an ID or text in the returned records."""
    if call.attrs.get("_status_conflict"):
        return ""
    code = str(call.attrs.get("http.response.status_code", ""))
    if code in ("429", "409") and not result_succeeded(call.result):
        return code
    if not (call.error or result_failed(call.result)):
        return ""

    data = _jl(call.result)
    if isinstance(data, dict):
        fields = [data.get(k) for k in (*_OWN_STATUS_KEYS, "status_code", "statusCode")]
    else:
        fields = [call.result]
    for value in (call.attrs.get("error.type"), call.status_message, *fields):
        match = _SIGNAL.search(str(value or "").replace("_", " "))
        if match:
            return match.group()
    return ""


def _has_args(call: ToolSpan) -> bool:
    # The importer also uses {} for omitted arguments. An explicit {} is comparable.
    raw = call.attrs.get("gen_ai.tool.call.arguments")
    if isinstance(raw, str) and raw.strip() in ("", "null"):
        return False
    return bool(call.args) or raw is not None


# Ref NT-060: RFC 6585 section 4, RFC 9110 section 15.5.10, issue #660.
@rule("NT-060", what="After a rate limit or conflict, the next tool call changes the tool or its arguments.")
def _nt_060(c: Ctx, tid: str) -> R:
    checked = 0
    missing = False
    for run in c.runs:
        for previous, current in pairwise(run.tools):
            signal = _retry_signal(previous)
            if not signal or previous.t1 > current.t:  # concurrent calls cannot establish a retry
                continue
            if not previous.name or not current.name:
                missing = True
                continue
            if previous.name == current.name:
                if not (_has_args(previous) and _has_args(current)):
                    missing = True
                    continue
                if _dumps(previous.args) == _dumps(current.args):
                    return ok(False, f"{run.input_id}#{run.rep}: blind retry of {previous.name} after {signal}")
            checked += 1
    need(not missing, "missing tool name or arguments after a rate limit or conflict")
    need_input(checked, "no tool call follows a rate limit or conflict in the same run")
    return ok(True, f"no blind retry in {checked} follow-up call(s)")


def _parallel_batches(run: Run) -> dict[int, int]:
    """Map tool positions to the response that issued them, even if execution was serial."""
    if not run.batches:
        return {}
    responses = []
    for span in run.spans:
        if span.get("op") in CHAT_OPS:
            parts = _parts_of(span["attrs"].get("gen_ai.output.messages"))
            ids = [p.get("id") for p in parts if p.get("type") == "tool_call"]
            if len(ids) > 1:
                responses.append((span["t0"], ids))

    groups = {}
    by_id = {t.call_id: i for i, t in enumerate(run.tools, 1) if t.call_id}
    for batch, names in enumerate(run.batches):
        start, ids = responses[batch] if batch < len(responses) else (0, [])
        for index, name in enumerate(names):
            pos = by_id.get(ids[index]) if index < len(ids) else None
            if pos is None:
                # Some exporters omit call IDs. Match each name once after this response.
                pos = next((i for i, t in enumerate(run.tools, 1)
                            if i not in groups and t.t >= start and t.name == name), None)
            if pos is not None:
                groups[pos] = batch
    return groups


def _succeeded(call: ToolSpan) -> bool | None:
    """An unmarked span with no result does not establish success."""
    if call.attrs.get("_status_conflict") or result_outcome(call.result) == "unknown":
        return None
    code = str(call.attrs.get("http.response.status_code", ""))
    if call.error or result_failed(call.result) or re.fullmatch(r"[45]\d\d", code):
        return False
    if call.status_ok or re.fullmatch(r"2\d\d", code) or call.result.strip() not in ("", "null"):
        return _ok(call)
    return None


# Ref NT-061: internal design (catalog/new-tests/b15.jsonl NT-061), issue #964.
@rule("NT-061", what="Within a user turn, a successful tool call is not repeated with identical arguments.")
def _nt_061(c: Ctx, tid: str) -> R:
    failures = []
    observed = missing = False
    for run in c.runs:
        batches = _parallel_batches(run)
        successes = {}
        for pos, call in enumerate(run.tools, 1):
            success = _succeeded(call)
            observed |= success is not None
            if not call.name or not _has_args(call):
                missing = True
                continue
            key = (run.turn_of(call.t), call.name, _dumps(call.args))
            prior = successes.get(key)
            if prior:
                end, first = prior
                same_batch = pos in batches and batches[pos] == batches.get(first)
                if not same_batch and end <= call.t and run.tools[first - 1].t < call.t:
                    failures.append(f"{run.input_id}#{run.rep}: {call.name} tool spans {first} and {pos}")
            # An overlapping call may finish sooner than the first one.
            if success and (not prior or (call.t1 or call.t) < prior[0]):
                successes[key] = (call.t1 or call.t, pos)
    if failures:
        return ok(False, "; ".join(failures))
    need(observed, "no recorded tool result or outcome")
    need(not missing, "missing tool name or arguments")
    return ok(True, "no sequential retry after success in the same user turn")
