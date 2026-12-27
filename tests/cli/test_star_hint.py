"""One-time GitHub star hint after the first fully passing command-line run."""

from __future__ import annotations

import argparse
import sys

import pytest

from agentest import cli, star_hint

HINT_TEXT = "If agentest helped, a \u2b50 helps other devs find it: https://github.com/srpadmanabhuni/agentest"


UNDER_PYTEST = [False]
TTY = {"stdout": True, "stderr": True}


@pytest.fixture
def terminal(monkeypatch, tmp_path, capsys):
    """A user at an interactive terminal, outside CI and pytest, with a fresh cache directory."""
    for var in (*star_hint.CI_ENV_VARS, star_hint.OPT_OUT_ENV, "AGENTEST_QUIET", "NO_COLOR", "PYTEST_CURRENT_TEST"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("AGENTEST_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(sys, "argv", ["agentest"])
    # pytest wraps sys.stdout/sys.stderr in capture objects whose isatty() is False, so the terminal check is stubbed.
    TTY.update(stdout=True, stderr=True)
    # PYTEST_CURRENT_TEST is set by pytest itself during the call phase, so the pytest check is stubbed instead.
    monkeypatch.setattr(star_hint, "_under_pytest", lambda: UNDER_PYTEST[0])
    UNDER_PYTEST[0] = False
    monkeypatch.setattr(star_hint, "_is_tty", lambda stream: TTY["stderr" if stream is sys.stderr else "stdout"])
    return capsys, tmp_path / "cache"


def _plain(text: str) -> str:
    return text.replace("\033[2m", "").replace("\033[0m", "")


def test_hint_text_is_exact():
    assert star_hint.HINT == HINT_TEXT


def test_shown_once_after_first_fully_passing_run(terminal):
    capsys, cache = terminal
    assert cli.main(["demo", "refill", "--fixed", "--no-color"]) == 0
    shown = capsys.readouterr().err
    assert _plain(shown).count(HINT_TEXT) == 1
    assert "\033[2m" in shown  # printed dim
    assert (cache / "star_hint_shown").is_file()
    assert cli.main(["demo", "refill", "--fixed", "--no-color"]) == 0
    assert HINT_TEXT not in capsys.readouterr().err
    assert cli.main(["run", "--agent", "mock", "--out", str(cache / "r.json")]) == 0
    assert HINT_TEXT not in capsys.readouterr().err


def test_not_shown_when_the_run_does_not_fully_pass(terminal):
    capsys, cache = terminal
    assert cli.main(["demo", "refill", "--no-color"]) == 1
    assert cli.main(["demo", "--no-color"]) == 0  # the default sample has failing checks
    assert HINT_TEXT not in capsys.readouterr().err
    assert not (cache / "star_hint_shown").exists()


def test_not_shown_for_commands_that_are_not_runs(terminal):
    capsys, _ = terminal
    assert cli.main(["version"]) == 0
    assert cli.main(["list"]) == 0
    assert HINT_TEXT not in capsys.readouterr().err


@pytest.mark.parametrize("var", ["CI", "GITHUB_ACTIONS", "GITLAB_CI", "BUILDKITE", "JENKINS_URL", "CIRCLECI", "TF_BUILD"])
def test_suppressed_in_ci(terminal, monkeypatch, var):
    capsys, cache = terminal
    monkeypatch.setenv(var, "true")
    assert cli.main(["demo", "refill", "--fixed", "--no-color"]) == 0
    assert HINT_TEXT not in capsys.readouterr().err
    assert not (cache / "star_hint_shown").exists()


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_suppressed_when_not_a_terminal(terminal, monkeypatch, stream):
    capsys, cache = terminal
    TTY[stream] = False
    assert cli.main(["demo", "refill", "--fixed", "--no-color"]) == 0
    assert HINT_TEXT not in capsys.readouterr().err
    assert not (cache / "star_hint_shown").exists()


def test_suppressed_by_env_opt_out(terminal, monkeypatch):
    capsys, cache = terminal
    monkeypatch.setenv("AGENTEST_NO_STAR_HINT", "1")
    assert cli.main(["demo", "refill", "--fixed", "--no-color"]) == 0
    assert HINT_TEXT not in capsys.readouterr().err
    assert not (cache / "star_hint_shown").exists()


@pytest.mark.parametrize("fmt", ["json", "sarif", "junit", "csv", "html"])
def test_suppressed_for_machine_formats(terminal, fmt):
    capsys, _ = terminal
    cli.main(["std", "run", "--agent", "a14", "--format", fmt])
    assert HINT_TEXT not in capsys.readouterr().err


def test_suppressed_under_pytest_plugin(terminal, monkeypatch):
    capsys, _ = terminal
    UNDER_PYTEST[0] = True
    assert cli.main(["demo", "refill", "--fixed", "--no-color"]) == 0
    assert HINT_TEXT not in capsys.readouterr().err


def test_suppressed_in_mcp_server_mode(terminal):
    args = argparse.Namespace(cmd="mcp")
    star_hint.note_results({"a": {"T1-001": {"status": "pass"}}})
    assert star_hint.suppressed(args)
    star_hint.maybe_show(args, 0)
    assert HINT_TEXT not in terminal[0].readouterr().err


def test_filesystem_errors_are_silent(terminal, monkeypatch):
    capsys, cache = terminal
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text("not a directory", encoding="utf-8")  # the cache path cannot hold the marker
    assert cli.main(["demo", "refill", "--fixed", "--no-color"]) == 0
    assert HINT_TEXT not in capsys.readouterr().err
