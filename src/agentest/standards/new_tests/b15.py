"""NT-060 (opt-in): blind retry after a rate limit or conflict, issue #660."""

from __future__ import annotations

import re
from itertools import pairwise

from agentest.standards.expr import R, ok
from agentest.standards.otel import ToolSpan, result_failed, result_succeeded
from agentest.standards.rules import _OWN_STATUS_KEYS, Ctx, _dumps, _jl, need, need_input, rule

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
