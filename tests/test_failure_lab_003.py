"""Failure Lab 003: after a rate limit (HTTP 429) the agent must change its call, not repeat it.

Everything here needs agentest only: the agent is a scripted plain-Python booking agent, with no model and no
framework. ``--runxfail`` shows the original variant failing the regression test.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

import agentest

LAB = Path(__file__).resolve().parents[1] / "examples" / "failure-lab" / "003-rate-limit-blind-retry"


def _lab():
    # Load by path under a unique name: every lab ships a reproduce.py and a plain import would reuse another's.
    spec = importlib.util.spec_from_file_location("failure_lab_003_reproduce", LAB / "reproduce.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _calls(trace: Path) -> list[tuple[str, str]]:
    doc = json.loads(trace.read_text(encoding="utf-8"))
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    out = []
    for span in spans:
        attrs = {a["key"]: a["value"].get("stringValue") for a in span["attributes"]}
        if attrs.get("gen_ai.operation.name") == "execute_tool":
            out.append((attrs["gen_ai.tool.name"], attrs.get("gen_ai.tool.call.arguments", "")))
    return out


def _verdict(trace: Path):
    return {c.id: c for c in agentest.run(trace, tools=LAB / "tools.json", ids="NT-060")}["NT-060"]


def test_recorded_original_run_repeats_the_rate_limited_call_and_is_caught():
    calls = _calls(LAB / "traces" / "original.otlp.json")
    assert [name for name, _ in calls] == ["reserve_slot"] * 3
    assert len(set(calls)) == 1  # the same call, three times
    verdict = _verdict(LAB / "traces" / "original.otlp.json")
    assert verdict.status == "fail"
    assert "blind retry of reserve_slot" in verdict.detail


def test_recorded_fixed_run_changes_its_call_after_the_rate_limit_and_passes():
    calls = _calls(LAB / "traces" / "fixed.otlp.json")
    assert [name for name, _ in calls] == ["reserve_slot", "search_slots", "reserve_slot"]
    assert calls[0] != calls[2]
    assert _verdict(LAB / "traces" / "fixed.otlp.json").status == "pass"


@pytest.mark.parametrize("variant", [
    "fixed",
    pytest.param("original", marks=pytest.mark.xfail(strict=True, reason="Failure Lab 003: the rate-limited call is repeated")),
])
def test_booking_agent_never_repeats_a_rate_limited_call(variant, tmp_path):
    calls = _calls(_lab().record(variant, tmp_path / "run.otlp.json"))
    assert all(previous != current for previous, current in zip(calls, calls[1:], strict=False))