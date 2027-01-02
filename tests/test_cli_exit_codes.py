"""The exit-code contract of agentest std run (docs/INTEROP.md, "Exit codes"): one test per table row."""

from __future__ import annotations

from pathlib import Path

import pytest

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
TRACE = str(ROOT / "examples" / "first_trace" / "trace.otlp.json")
AGENTS = str(ROOT / "examples" / "agnostic_demo" / "agents")


def _code(argv: list[str]) -> int:
    try:
        return main(argv)
    except SystemExit as exc:  # argparse and fatal-input paths may exit instead of returning
        return int(exc.code or 0)


@pytest.mark.parametrize("ids", ["", " , "])
def test_run_rejects_empty_id_selection(ids, capsys):
    assert _code(["std", "run", "--otlp", TRACE, "--ids", ids, "--format", "json"]) == 2
    assert "--ids requires at least one check ID or class" in capsys.readouterr().out


def test_clean_run_exits_0():
    assert _code(["std", "run", "--otlp", TRACE, "--format", "json"]) == 0


def test_fail_without_strict_exits_0():
    assert _code(["std", "run", "--agents", AGENTS, "--agent", "refill_bot_buggy", "--format", "json"]) == 0


def test_strict_with_a_failure_exits_1():
    assert _code(["std", "run", "--agents", AGENTS, "--agent", "refill_bot_buggy", "--strict", "--format", "json"]) == 1


def test_strict_with_no_failure_exits_0():
    assert _code(["std", "run", "--agents", AGENTS, "--agent", "refill_bot", "--strict", "--format", "json"]) == 0


def test_max_na_exceeded_exits_1():
    assert _code(["std", "run", "--otlp", TRACE, "--max-na", "0", "--format", "json"]) == 1


@pytest.mark.parametrize("argv", [
    ["std", "run", "--otlp", "does-not-exist.otlp.json", "--format", "json"],
    ["std", "run", "--agents", "no-such-agents-dir", "--format", "json"],
    ["std", "run", "--otlp", TRACE, "--ids", "ZZ-999", "--format", "json"],
], ids=["missing-trace", "bad-agents-dir", "unknown-id"])
def test_unusable_input_exits_2(argv):
    assert _code(argv) == 2
