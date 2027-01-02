"""Readable check-name aliases select the same checks as the IDs they stand for."""

from __future__ import annotations

import importlib.metadata
import re
import subprocess
import sys
from pathlib import Path

import pytest

from agentest import CheckFailure, assert_checks, assert_passes, run
from agentest.standards.aliases import CHECK_ALIASES, EXTRA_ALIASES, resolve_alias, resolve_selection
from agentest.standards.rules import RULES

pytest_plugins = ["pytester"]

ROOT = Path(__file__).resolve().parents[1]
BUGGY = (ROOT / "examples/agnostic_demo/agents/refill_bot_buggy").as_posix()
RESERVED = {"T1", "T2", "T3", "T4", "T5", "T6", "T7", "X", "NT"}


def test_every_check_has_one_alias_and_aliases_are_unique_kebab_case() -> None:
    from agentest.standards.catalog import EXPERIMENTAL_IDS
    from agentest.standards.packs import pack_rules

    selectable = set(RULES) | set(pack_rules()) | set(EXPERIMENTAL_IDS)
    assert set(CHECK_ALIASES) == selectable
    aliases = list(CHECK_ALIASES.values())
    assert len(set(aliases)) == len(aliases)
    assert all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", a) for a in aliases)
    assert not {a.upper() for a in aliases} & (selectable | RESERVED)
    assert not set(EXTRA_ALIASES) & set(aliases)


def test_documented_examples_resolve() -> None:
    assert CHECK_ALIASES["T1-018"] == "api-success-flag-matches-terminal-oracle"
    assert resolve_alias("unearned-success") == "T1-018"
    assert resolve_alias("prompt-injection") == "T4"
    assert resolve_alias("Unearned_Success") == "T1-018"
    assert resolve_alias("T1-018") == "T1-018"
    assert resolve_selection("unearned-success, T4-003,prompt-injection") == "T1-018, T4-003,T4"


def test_run_with_aliases_matches_ids() -> None:
    by_alias = run(BUGGY, ids=["unearned-success"])
    by_id = run(BUGGY, ids=["T1-018"])
    assert by_alias.verdicts == by_id.verdicts
    assert [(c.id, c.status) for c in by_alias.checks] == [("T1-018", "fail")]
    assert run(BUGGY, ids="prompt-injection").verdicts == run(BUGGY, ids="T4").verdicts
    mixed = run(BUGGY, ids=["unearned-success", "T1-005"])
    assert mixed.verdicts == run(BUGGY, ids=["T1-018", "T1-005"]).verdicts


def test_assert_checks_and_assert_passes_accept_aliases() -> None:
    with pytest.raises(CheckFailure) as alias_err:
        assert_checks(BUGGY, ["unearned-success"])
    with pytest.raises(CheckFailure) as id_err:
        assert_checks(BUGGY, ["T1-018"])
    assert str(alias_err.value) == str(id_err.value)
    result = run(BUGGY)
    with pytest.raises(CheckFailure):
        assert_checks(result, ["unearned-success"])
    with pytest.raises(AssertionError, match="T1-018"):
        assert_passes(result, ["unearned-success"])


def test_unknown_alias_is_still_an_error() -> None:
    from agentest import RunError

    with pytest.raises(RunError, match="not-a-real-check"):
        run(BUGGY, ids=["not-a-real-check"])


def _cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "agentest", *args], cwd=ROOT, capture_output=True, text=True)


def test_cli_ids_accept_aliases() -> None:
    trace = "examples/agnostic_demo/agents/refill_bot_buggy/traces/refill_bot_buggy.otlp.jsonl"
    base = ["std", "run", "--otlp", trace, "--format", "json"]
    a = _cli(*base, "--ids", "unearned-success,prompt-injection", "--json", "/dev/stdout")
    b = _cli(*base, "--ids", "T1-018,T4", "--json", "/dev/stdout")
    assert a.returncode == b.returncode
    assert '"T1-018"' in a.stdout
    scan_a = _cli("scan", trace, "--ids", "unearned-success", "--badge-out", "/tmp/alias-a.svg")
    scan_b = _cli("scan", trace, "--ids", "T1-018", "--badge-out", "/tmp/alias-b.svg")
    assert scan_a.returncode == scan_b.returncode
    bad = _cli("std", "run", "--otlp", trace, "--ids", "no-such-alias")
    assert bad.returncode == 2


@pytest.fixture
def pt(pytester: pytest.Pytester) -> pytest.Pytester:
    if not any(e.name == "agentest" for e in importlib.metadata.entry_points(group="pytest11")):
        pytester.makeconftest("pytest_plugins = ['agentest.pytest_plugin']\n")
    return pytester


def test_pytest_marker_accepts_aliases(pt: pytest.Pytester) -> None:
    pt.makepyfile(
        f"""
        import pytest

        @pytest.mark.agentest(trace={BUGGY!r}, checks=["unearned-success"])
        def test_alias():
            pass

        @pytest.mark.agentest(trace={BUGGY!r}, checks=["T1-018"])
        def test_id():
            pass
        """
    )
    res = pt.runpytest()
    res.assert_outcomes(failed=2)
    out = res.stdout.str()
    assert "FAILED test_pytest_marker_accepts_aliases.py::test_alias" in out
    assert "FAILED test_pytest_marker_accepts_aliases.py::test_id" in out
    assert "FAIL  T1-018" in out
