"""--max-na N: an opt-in gate on the number of n/a checks that apply to the run (issue #405)."""
from pathlib import Path

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "examples" / "regression_suite" / "regression.yaml"
AGENTS = ROOT / "examples" / "agnostic_demo" / "agents"
# T1-018 passes; T3-008 and T5-011 are n/a and apply (no tenancy published); T6-004 and T6-010 are n/a with
# applies: false (the run did not include the input they need), so the gate does not count them.
BASE = ["std", "run", "--agents", str(AGENTS), "--agent", "refill_bot", "--config", str(CFG),
        "--ids", "T1-018,T6-004,T6-010,T3-008,T5-011"]


def test_default_ignores_na():
    assert main(BASE) == 0
    assert main([*BASE, "--strict"]) == 0


def test_max_na_fails_when_the_limit_is_exceeded(capsys):
    assert main([*BASE, "--max-na", "1"]) == 1
    err = capsys.readouterr().err
    assert "2 checks that apply to this run are n/a, more than --max-na 1" in err
    assert "4 n/a in all; 2 do not apply" in err
    assert "of those that apply, 2 need a declaration in the agent's metadata" in err  # T3-008, T5-011: tenancy


def test_max_na_passes_at_or_below_the_limit():
    assert main([*BASE, "--max-na", "2"]) == 0


def test_max_na_does_not_count_checks_that_do_not_apply():
    # Four n/a in all, but only two apply: a limit the applicable checks meet passes.
    assert main([*BASE, "--max-na", "3"]) == 0
    only_na = ["std", "run", "--agents", str(AGENTS), "--agent", "refill_bot", "--config", str(CFG), "--ids", "T6-004,T6-010"]
    assert main([*only_na, "--max-na", "0"]) == 0


def test_max_na_also_gates_a_piped_report(capsys):
    assert main([*BASE, "--format", "csv", "--max-na", "0"]) == 1
