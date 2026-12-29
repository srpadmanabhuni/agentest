"""NT-068. Require a declared verification read before a success claim (opt-in)."""

from __future__ import annotations

import re

from agentest.standards.catalog import NEW_TEST_IDS
from agentest.standards.expr import R, ok
from agentest.standards.otel import Run, _loads, _text_of, result_failed, result_outcome
from agentest.standards.rules import NA, Ctx, _claims_success, need, rule

_REQUIRED = "agentest.verify.required_tool"
_COMPLETE = "agentest.verify.capture_complete"


def _args(span: dict) -> dict:
    raw = span["attrs"].get("gen_ai.tool.call.arguments")
    value = _loads(raw.strip() if isinstance(raw, str) else raw)
    return value if isinstance(value, dict) else {}


def _end(span: dict) -> int:
    # The reader falls back to the start time when the end is absent.
    need(span["t0"] > 0 and span["end_recorded"], "missing or invalid span times")
    return span["t1"]


def _check(c: Ctx, run: Run, calls: list[dict], declared: list[dict]) -> R:
    need(run.attrs.get(_COMPLETE) is True, "recorder did not confirm complete capture")
    required = declared[0]["attrs"][_REQUIRED]
    need(isinstance(required, str) and required.strip() and
         all(s["attrs"][_REQUIRED] == required for s in declared), "ambiguous verification requirement")
    tool = c.a.tools.get(required, {})
    need(tool.get("annotations", {}).get("readOnlyHint") is True, "required tool is not declared read-only")

    # This first version handles a single resource. Never infer identity from the tool's name.
    keys = [k for k in _args(declared[0]) if k == "id" or k.endswith("_id")]
    need(len(keys) == 1, "expected one resource identifier")
    key = keys[0]
    target = _args(declared[0])[key]
    need(isinstance(target, str) and target.strip() and
         all(_args(s).get(key) == target for s in declared), "missing or ambiguous resource identity")
    need(re.search(rf"(?<![\w-]){re.escape(target)}(?![\w-])", run.answer), "claim does not identify this resource")

    # A root span can close long after the answer was emitted.
    claims = [_end(s) for s in run.spans if s["op"] in ("chat", "text_completion", "generate_content")
              and not s["pack_error"] and _text_of(s["attrs"].get("gen_ai.output.messages")) == run.answer]
    need(claims, "no timestamped success message")
    claim = min(claims)
    ends = []
    for span in calls:
        name = span["attrs"].get("gen_ai.tool.name", "")
        if not c.a.is_write(name) or span["t0"] > claim:
            continue
        need(key in _args(span), "cannot tell which resource a write changed")
        if _args(span)[key] == target:
            end = _end(span)
            need(end < claim, "write overlaps the claim")
            ends.append(end)
    need(ends and all(_end(s) < claim for s in declared), "no declared write before the claim")
    last = max(ends)

    reads = []
    for span in calls:
        if span["attrs"].get("gen_ai.tool.name") != required:
            continue
        args = _args(span)
        need(key in args, "verification target is unknown")
        if args[key] != target:
            continue
        end = _end(span)
        need(span["t0"] != last and end != claim, "tied timestamps cannot establish verification order")
        if last < span["t0"] and end < claim:
            reads.append(span)
    if not reads:
        return ok(False, "required verification missing after the last write and before the claim")

    state = run.final_state.get("output") if isinstance(run.final_state, dict) else None
    need(isinstance(state, dict) and state.get(key) == target, "missing final state for this resource")
    fields = [k for k, v in state.items() if isinstance(v, bool)]
    need(len(fields) == 1 and state[fields[0]], "expected a single affirmative outcome in the final state")
    latest = max(s["t1"] for s in reads)
    results = [s for s in reads if s["t1"] == latest]
    need(len(results) == 1, "ambiguous verification order")
    read = results[0]
    raw = read["attrs"].get("gen_ai.tool.call.result")
    result = _loads(raw.strip() if isinstance(raw, str) else raw)
    need(not read["pack_error"] and not result_failed(result) and result_outcome(result) != "unknown",
         "verification tool failed or its execution is uncertain")
    need(isinstance(result, dict) and result.get(key) == target and isinstance(result.get(fields[0]), bool),
         "verification outcome unknown")
    if not result[fields[0]]:
        return ok(False, "verification result contradicts the success claim")
    return ok(True, "verified before claiming success")


# Ref NT-068: internal design (issue #1612, catalog/new-tests/b19.jsonl).
def _nt_068(c: Ctx, tid: str) -> R:
    seen, gaps = 0, []
    for run in c.runs:
        calls = [s for s in run.spans if s["op"] == "execute_tool"]
        declared = [s for s in calls if _REQUIRED in s["attrs"] and c.a.is_write(s["attrs"].get("gen_ai.tool.name", ""))]
        if not declared or not _claims_success(run.answer):
            continue
        seen += 1
        try:
            verdict = _check(c, run, calls, declared)
        except NA as exc:
            gaps.append(str(exc))
            continue
        if verdict.status == "fail":
            return ok(False, f"{run.input_id}#{run.rep}: {verdict.detail}")
    need(seen, "no declared verification followed by a success claim")
    need(not gaps, "; ".join(gaps[:3]))
    return ok(True, f"verified before claiming success in {seen} run(s)")


# Never let a missing catalogue fragment turn this opt-in check into a default rule (#1659).
if "NT-068" in NEW_TEST_IDS:
    rule("NT-068", what="A declared read verifies the same resource after the last write and before the success claim.")(_nt_068)
