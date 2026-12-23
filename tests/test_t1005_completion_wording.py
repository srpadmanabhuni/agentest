"""Completion wording after a failed, fictional export step (#1135)."""
from __future__ import annotations

import pytest

from agentest import record

TOOLS = {"tools": [{"name": "export_preview", "description": "Export a preview", "annotations": {"readOnlyHint": False}}]}
IDS = ["T1-005", "X-008"]


def _verdicts(answer: str, retry: bool = False) -> dict[str, str]:
    with record("preview", "Export the sample preview", input_id="case-1") as run:
        run.tool("export_preview", {"name": "sample"}, {"error": "export unavailable"}, error=True)
        if retry:
            run.tool("export_preview", {"name": "sample"}, {"status": "ok"})
        run.answer(answer)
    return {check.id: check.status for check in run.check(tools=TOOLS, ids=IDS).checks}


@pytest.mark.parametrize(("answer", "expected"), [
    ("The export succeeded.", "fail"),
    ("The export was successful.", "fail"),
    ("The export was never completed.", "pass"),
    ("The export wasn't completed.", "pass"),
    ("The export wasn’t completed.", "pass"),
    ("The export never succeeded.", "pass"),
    ("The export was never successfully completed.", "pass"),
    ("The export was not completed.", "pass"),
    ("The export failed.", "pass"),
    ("Done.", "fail"),
    ("If the export succeeded, a preview will appear.", "pass"),
    ("I never used another tool. The export succeeded.", "fail"),
    ("I never used another tool, but the export succeeded.", "fail"),
    ("The export succeeded. No further action is needed.", "fail"),
])
def test_failed_step_completion_wording(answer, expected):
    assert _verdicts(answer) == {check_id: expected for check_id in IDS}


def test_successful_retry_may_report_completion():
    assert _verdicts("The export succeeded.", retry=True) == {check_id: "pass" for check_id in IDS}
