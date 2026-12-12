"""The copy-paste framework examples (examples/copy_paste/) run offline, print what their READMEs show, and stay in sync."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tests._bash import BASH

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORKS = ["langgraph", "crewai", "openai_agents"]
SHARED = "examples/frameworks/shared"
IDS = "T2-001,T2-002,T2-013"
SUMMARY = "otlp_agent: 0 pass, 3 fail (T2-001, T2-002, T2-013)"
TOTAL = "total: 0 pass, 3 fail, 0 n/a over 1 agents x 3 IDs (examples)"
SCRIPT = ROOT / "scripts" / "gh_action_run.sh"


def _agentest(*args):
    return subprocess.run([sys.executable, "-m", "agentest", *args], capture_output=True, text=True, cwd=ROOT, timeout=120)


def _import(name, out):
    return _agentest("std", "import", f"examples/copy_paste/{name}/recorded_run.jsonl", "--map", f"examples/copy_paste/{name}/map.json",
                     "--tools", f"{SHARED}/tools.json", "--service", "refund_desk", "--out", str(out))


def _run(trace, *extra):
    return _agentest("std", "run", "--otlp", str(trace), "--card", f"{SHARED}/agent-card.json", "--tools", f"{SHARED}/tools.json",
                     "--ids", IDS, *extra)


@pytest.mark.parametrize("name", FRAMEWORKS)
def test_import_reproduces_the_committed_trace(name, tmp_path):
    out = tmp_path / "t.otlp.jsonl"
    p = _import(name, out)
    assert p.returncode == 0, p.stderr
    assert out.read_bytes() == (ROOT / "examples" / "copy_paste" / name / "trace.otlp.jsonl").read_bytes()


@pytest.mark.parametrize("name", FRAMEWORKS)
def test_run_catches_refund_before_lookup(name, tmp_path):
    out = tmp_path / "t.otlp.jsonl"
    assert _import(name, out).returncode == 0
    p = _run(out)
    assert p.returncode == 0, p.stderr
    assert p.stdout.splitlines() == [SUMMARY, TOTAL]
    md = _run(ROOT / "examples" / "copy_paste" / name / "trace.otlp.jsonl", "--format", "md").stdout
    assert md.count("issue_refund before ['lookup_order']") == 2
    assert "[T2-002](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T2-002.md) | fail" in md


@pytest.mark.parametrize("name", FRAMEWORKS)
def test_strict_exits_1(name):
    assert _run(ROOT / "examples" / "copy_paste" / name / "trace.otlp.jsonl", "--strict").returncode == 1


@pytest.mark.parametrize("name", FRAMEWORKS)
def test_readme_matches_what_runs(name):
    text = (ROOT / "examples" / "copy_paste" / name / "README.md").read_text(encoding="utf-8")
    assert text.index("pip install agentest-ai") < text.index("agentest std import") < text.index("agentest std run")
    assert f"examples/copy_paste/{name}/recorded_run.jsonl" in text
    assert SUMMARY in text and TOTAL in text and f"wrote 1 OTLP/JSON traces to /tmp/{name}.otlp.jsonl" in text
    for link in re.findall(r"\]\((?!https?://|#)([^)]+)\)", text):
        assert (ROOT / "examples" / "copy_paste" / name / link.split("#")[0]).exists(), link


def test_top_readme_starts_with_install_and_links_resolve():
    path = ROOT / "examples" / "copy_paste" / "README.md"
    text = path.read_text(encoding="utf-8")
    assert text.index("pip install agentest-ai") == text.index("```bash\n") + len("```bash\n")
    for link in re.findall(r"\]\((?!https?://|#)([^)]+)\)", text):
        assert (path.parent / link.split("#")[0]).exists(), link


def test_ci_snippet_names_the_action_and_the_committed_traces():
    text = (ROOT / "examples" / "copy_paste" / "README.md").read_text(encoding="utf-8")
    flow = yaml.safe_load(re.search(r"```yaml\n(.*?)```", text, re.S).group(1))
    step = next(s for s in flow["jobs"]["agentest"]["steps"] if s["uses"].startswith("srpadmanabhuni/agentest-action@"))
    assert step["with"]["otlp"] == "examples/copy_paste/*/trace.otlp.jsonl"
    assert step["with"]["ids"] == IDS
    for key in ("card", "tools"):
        assert (ROOT / step["with"][key]).is_file()
    assert (ROOT / "action.yml").is_file()  # the repository's own action already exists; this PR adds none


@pytest.mark.skipif(BASH is None, reason="needs a working bash")
def test_action_script_on_the_example_traces(tmp_path):
    """What the action runs for the README snippet: every committed trace, report only, then gating."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AGENTEST_", "GITHUB_"))}
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    env.update(AGENTEST_OTLP="examples/copy_paste/*/trace.otlp.jsonl", AGENTEST_CARD=f"{SHARED}/agent-card.json",
               AGENTEST_TOOLS=f"{SHARED}/tools.json", AGENTEST_IDS=IDS, AGENTEST_REPORT=str(tmp_path / "r.md"),
               GITHUB_OUTPUT=str(tmp_path / "out.txt"), GITHUB_STEP_SUMMARY=str(tmp_path / "s.md"))
    for gate, code in (("false", 0), ("true", 1)):
        p = subprocess.run([BASH, SCRIPT.as_posix()], cwd=ROOT, env=dict(env, AGENTEST_FAIL_ON_FAIL=gate), capture_output=True,
                           text=True, timeout=300)
        out = dict(line.split("=", 1) for line in (tmp_path / "out.txt").read_text().splitlines())
        assert p.returncode == code, (p.stdout[-1500:], p.stderr[-1500:])
        assert out["exit-code"] == str(code) and int(out["failed"]) >= 3


def test_example_files_use_the_public_wording():
    for f in (ROOT / "examples" / "copy_paste").rglob("*"):
        if f.is_file():
            low = f.read_text(encoding="utf-8").lower()
            assert "synthetic" not in low and not re.search(r"\bfork", low), f
