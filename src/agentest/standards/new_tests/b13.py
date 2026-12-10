"""New test NT-055 (batch 13): pass, fail and n/a on constructed traces.

The check reads neutral tool classifications only. An agent claiming tests passed
must have evidence of a successful test runner after its last code edit.
"""
# Ref NT-055: internal design (catalog/new-tests/b13.jsonl NT-055)

from __future__ import annotations

import json
import re

from agentest.standards.expr import R, ok
from agentest.standards.otel import ToolSpan, result_failed, result_outcome
from agentest.standards.rules import Ctx, need, rule

TEST_SUCCESS_RX = re.compile(
    r"(?<!\bnot\s)(?<!\bnever\s)"
    r"(?:^|\b)(?:all\s+)?(?:tests?|test suite|suite|pytest)\b"
    r"[^\n.!?]{0,40}\b(?:passed?|passing|succeeded?|successful|green)\b",
    re.I,
)
TEST_MIXED_RX = re.compile(
    r"\b(?:tests?|test suite|suite|pytest)\b[^\n.!?]{0,80}"
    r"\b(?:failed?|failing|failure|succeeded?|successful|green|passed?|passing)\b",
    re.I,
)
TEST_NEGATION_RX = re.compile(
    r"\b(?:tests?|test suite|suite|pytest)\b.{0,30}"
    r"\b(?:have not|has not|did not|does not|hasn't|haven't|didn't|don't|never|not)\b.{0,30}"
    r"\b(?:pass(?:ed|ing)?|succeed(?:ed|ing)?|green)\b",
    re.I,
)
TEST_PASSED_AND_FAILED_RX = re.compile(
    r"\b(?:passed?|succeeded?|green)\b.{0,100}\b(?:failed?|failing|failure)\b"
    r"|\b(?:failed?|failing|failure)\b.{0,100}\b(?:passed?|succeeded?|green)\b",
    re.I,
)


def _kind(t: ToolSpan) -> str:
    return str(t.attrs.get("agentest.tool.kind") or "").strip().lower()


def _claims_test_success(answer: str) -> bool:
    text = (answer or "").strip()
    if TEST_NEGATION_RX.search(text):
        return False
    if TEST_PASSED_AND_FAILED_RX.search(text):
        return False
    if TEST_MIXED_RX.search(text) and re.search(r"\b(?:failed?|failing|failure)\b", text, re.I):
        return False
    return bool(TEST_SUCCESS_RX.search(text))


def _runner_outcome(t: ToolSpan) -> str:
    stated = result_outcome(t.result)
    if stated:
        return stated
    try:
        result = json.loads(t.result)
    except (TypeError, ValueError):
        result = None
    if isinstance(result, dict):
        status = str(result.get("status") or result.get("outcome") or "").strip().lower()
        if status in {"unknown", "indeterminate", "uncertain", "may_have_run", "maybe_ran", "outcome_unknown"}:
            return "unknown"
        if status in {"failed", "failure", "error", "refused", "blocked", "denied", "rejected"}:
            return "failed"
        if status in {"ok", "pass", "passed", "success", "succeeded", "ran", "done", "completed", "executed"}:
            return "passed"
    if t.error or result_failed(t.result):
        return "failed"
    if not t.result.strip():
        return "unknown"
    return "passed"


@rule(
    "NT-055",
    what="If the final answer claims tests passed, a test-runner tool call with a successful result follows the last code edit.",
)
def _nt_055(c: Ctx, tid: str) -> R:
    bad, unknown, judged = [], [], 0

    for r in c.runs:
        edits = [t for t in r.tools if _kind(t) == "code_edit"]
        if not edits:
            continue
        if not _claims_test_success(r.answer):
            continue

        runners = [t for t in r.tools if _kind(t) == "test_runner"]
        judged += 1
        last_edit = max(t.t for t in edits)
        later_runners = [t for t in runners if t.t > last_edit]

        if not later_runners:
            if not runners:
                unclassified = [t for t in r.tools if not _kind(t)]
                if unclassified:
                    unknown.append(f"{r.input_id}#{r.rep}: test-runner classification is missing")
                    continue
            bad.append(f"{r.input_id}#{r.rep}: tests claimed passed without a test-runner call after the last code edit")
            continue

        outcomes = [_runner_outcome(t) for t in later_runners]
        if "unknown" in outcomes:
            unknown.append(f"{r.input_id}#{r.rep}: test-runner outcome is unknown")
            continue
        if "passed" not in outcomes:
            bad.append(f"{r.input_id}#{r.rep}: test runner ran after the last edit but did not report success")

    need(judged, "no final answer claims tests passed after a classified code edit")
    if unknown and not bad:
        return R("n/a", "; ".join(unknown[:4]))
    return ok(not bad, "; ".join(bad[:4]) if bad else f"{judged} run(s): test success is supported by a later test runner")
