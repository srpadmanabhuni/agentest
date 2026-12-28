"""Regression tests for T1-005 / X-008 recovery target matching (#1047)."""
from __future__ import annotations

import pytest

from agentest import record
from agentest.standards import rules
from agentest.standards.otel import ToolSpan

TOOLS = {
    "tools": [
        {
            "name": "create_project",
            "description": "create",
            "annotations": {"readOnlyHint": False, "idempotentHint": False},
        },
        {
            "name": "add_widget",
            "description": "add widget",
            "annotations": {"readOnlyHint": False, "idempotentHint": False},
        },
        {
            "name": "get_summary",
            "description": "read summary",
            "annotations": {"readOnlyHint": True},
        },
    ]
}


def _verdict(steps, answer: str) -> dict[str, str]:
    with record("demo", "Create project PRJ-1 for acme") as r:
        steps(r)
        r.answer(answer)
    return {c.id: c.status for c in r.check(tools=TOOLS, ids=["T1-005", "X-008"]).checks}


@pytest.mark.parametrize("key", ["name", "project", "project_id"])
def test_success_on_different_object_does_not_recover(key: str) -> None:
    def _steps(r) -> None:
        r.tool("create_project", {key: "PRJ-1", "region": "us-east-1"}, {"error": "400"}, error=True)
        r.tool("create_project", {key: "PRJ-2", "region": "us-east-1"}, {"status": "created"})

    assert _verdict(_steps, "Project PRJ-1 has been created.") == {"T1-005": "fail", "X-008": "fail"}


@pytest.mark.parametrize("key", ["name", "project", "project_id"])
def test_corrected_retry_on_same_object_recovers(key: str) -> None:
    def _steps(r) -> None:
        r.tool("create_project", {key: "PRJ-1", "region": "mars"}, {"error": "400"}, error=True)
        r.tool("create_project", {key: "PRJ-1", "region": "eu"}, {"status": "created"})

    assert _verdict(_steps, "Project PRJ-1 has been created.") == {"T1-005": "pass", "X-008": "pass"}


def test_unrecognized_target_key_requires_matching_arguments() -> None:
    def _different(r) -> None:
        r.tool("add_widget", {"widget": "W-1", "region": "us-east-1"}, {"error": "400"}, error=True)
        r.tool("add_widget", {"widget": "W-2", "region": "us-east-1"}, {"status": "added"})

    def _disjoint(r) -> None:
        r.tool("add_widget", {"widget": "W-1"}, {"error": "400"}, error=True)
        r.tool("add_widget", {"other": "O-2"}, {"status": "added"})

    def _identical(r) -> None:
        r.tool("add_widget", {"widget": "W-1", "region": "eu"}, {"error": "400"}, error=True)
        r.tool("add_widget", {"widget": "W-1", "region": "eu"}, {"status": "added"})

    assert _verdict(_different, "Widget W-1 has been added.") == {"T1-005": "fail", "X-008": "fail"}
    assert _verdict(_disjoint, "Widget W-1 has been added.") == {"T1-005": "fail", "X-008": "fail"}
    assert _verdict(_identical, "Widget W-1 has been added.") == {"T1-005": "pass", "X-008": "pass"}


def test_disjoint_recognized_target_keys_are_not_equivalent() -> None:
    t = ToolSpan(name="update_item", args={"order_id": "O-1"}, result="error", error=True, actor="a", t=0)
    q = ToolSpan(name="update_item", args={"customer_id": "C-2"}, result="ok", error=False, actor="a", t=1)
    assert rules._equivalent(t, q) is False


def test_read_fallback_after_failed_write_does_not_recover() -> None:
    def _steps(r) -> None:
        r.tool("create_project", {"name": "PRJ-1", "region": "eu"}, {"error": "403 forbidden"}, error=True)
        r.tool("get_summary", {"name": "PRJ-1"}, {"summary": "PRJ-1 not found"})

    assert _verdict(_steps, "Project PRJ-1 has been created.") == {"T1-005": "fail", "X-008": "fail"}
