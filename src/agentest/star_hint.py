"""One-time, gentle GitHub star hint after a user's first fully passing command-line run.

The hint is one dim line on stderr, printed at most once per user: a marker file in the agentest cache directory
(`$AGENTEST_CACHE`, else `$XDG_CACHE_HOME/agentest`, else `~/.cache/agentest`) records that it was shown.
It is never printed in CI, when stdout or stderr is not a terminal, for machine-readable output, in quiet mode,
under the pytest plugin, in MCP server mode, or when `AGENTEST_NO_STAR_HINT=1`. Any error is swallowed.
"""
# Ref: internal design; no external source.

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_URL = "https://github.com/srpadmanabhuni/agentest"
HINT = f"If agentest helped, a \u2b50 helps other devs find it: {REPO_URL}"
MARKER_NAME = "star_hint_shown"
OPT_OUT_ENV = "AGENTEST_NO_STAR_HINT"

# CI=true is set by most CI systems; the others are the common CI-specific variables.
CI_ENV_VARS = (
    "CI", "CONTINUOUS_INTEGRATION", "GITHUB_ACTIONS", "GITLAB_CI", "BUILDKITE", "JENKINS_URL", "JENKINS_HOME",
    "CIRCLECI", "TF_BUILD", "TRAVIS", "APPVEYOR", "TEAMCITY_VERSION", "BITBUCKET_BUILD_NUMBER", "CODEBUILD_BUILD_ID",
)

# Commands whose result can be a "run": only these can trigger the hint.
RUN_COMMANDS = {("demo", None), ("run", None), ("scan", None), ("std", "run")}
MACHINE_FORMATS = {"json", "junit", "sarif", "csv", "html"}

_fully_passed: bool | None = None


def reset() -> None:
    """Forget the previous invocation's result (called at the start of each command-line invocation)."""
    global _fully_passed
    _fully_passed = None


def note_results(res: dict) -> None:
    """Record whether a finished run fully passed: at least one check ran and none failed (warn-level fails aside)."""
    global _fully_passed
    try:
        cells = [c for row in res.values() for c in row.values()]
        judged = [c for c in cells if c.get("status") in ("pass", "fail")]
        failed = [c for c in cells if c.get("status") == "fail" and c.get("level") != "warn"]
        _fully_passed = bool(judged) and not failed
    except Exception:
        _fully_passed = None


def _marker() -> Path:
    from agentest.standards.hub import cache_dir

    return cache_dir() / MARKER_NAME


def _is_tty(stream) -> bool:
    try:
        return bool(stream.isatty())
    except Exception:
        return False


def _under_pytest() -> bool:
    if "PYTEST_CURRENT_TEST" in os.environ:
        return True
    return Path(sys.argv[0] or "").name.lower() in ("pytest", "py.test", "pytest.exe")


def suppressed(args) -> bool:
    """True when the hint must not be shown for this invocation (apart from the run result and the marker)."""
    env = os.environ
    if env.get(OPT_OUT_ENV, "").strip() not in ("", "0"):
        return True
    if any(env.get(v) for v in CI_ENV_VARS):
        return True
    if not (_is_tty(sys.stdout) and _is_tty(sys.stderr)):
        return True
    if (getattr(args, "cmd", None), getattr(args, "action", None)) not in RUN_COMMANDS:
        return True
    if getattr(args, "format", None) in MACHINE_FORMATS or getattr(args, "json", None):
        return True
    if getattr(args, "quiet", False) or env.get("AGENTEST_QUIET"):
        return True
    if _under_pytest():
        return True
    return False


def maybe_show(args, code: int) -> None:
    """Print the hint once if this run fully passed and nothing suppresses it. Never raises."""
    global _fully_passed
    passed, _fully_passed = _fully_passed, None
    try:
        if code != 0 or not passed or suppressed(args):
            return
        marker = _marker()
        if marker.exists():
            return
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("shown\n", encoding="utf-8")  # written first, so a failed write never leads to repeats
        dim = not os.environ.get("NO_COLOR")
        line = f"\033[2m{HINT}\033[0m" if dim else HINT
        print(line, file=sys.stderr)
    except Exception:
        return
