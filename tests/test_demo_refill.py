"""`agentest demo refill`: the refill example ships in the wheel, so the first FAIL needs no clone.

The packaged files are the standard agent files the judge reads for any agent (AgentCard, tools list, OTLP traces). The
command runs the same judge as ``std run``; nothing in a check refers to the example.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from agentest.cli import build_parser, main

ROOT = Path(__file__).resolve().parents[1]
PACKED = ROOT / "src" / "agentest" / "demo_data" / "refill"
SOURCE = ROOT / "examples" / "agnostic_demo" / "agents"
AGENTS = ("refill_bot", "refill_bot_buggy")
SHIPPED = (
    "refill/refill_bot/agent-card.json",
    "refill/refill_bot/tools.json",
    "refill/refill_bot/traces/refill_bot.otlp.jsonl",
    "refill/refill_bot_buggy/agent-card.json",
    "refill/refill_bot_buggy/tools.json",
    "refill/refill_bot_buggy/traces/refill_bot_buggy.otlp.jsonl",
)


def _run(args, capsys, monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    code = main(args)
    return code, capsys.readouterr()


def test_demo_takes_an_example_name():
    parser = build_parser()
    demo = next(a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction").choices["demo"]
    assert "refill" in demo.format_help()
    assert "agentest demo refill" in parser.format_help()


def test_packaged_files_equal_the_example_folder():
    for agent in AGENTS:
        packed = sorted(p.relative_to(PACKED / agent) for p in (PACKED / agent).rglob("*") if p.is_file())
        source = sorted(p.relative_to(SOURCE / agent) for p in (SOURCE / agent).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
        assert packed == source
        for rel in packed:
            assert (PACKED / agent / rel).read_bytes() == (SOURCE / agent / rel).read_bytes(), f"{agent}/{rel} differs; copy examples/agnostic_demo/agents/{agent} again"


def test_buggy_build_exits_1_with_the_t1_018_fail_line(capsys, monkeypatch):
    code, cap = _run(["demo", "refill"], capsys, monkeypatch)
    assert code == 1
    assert "bundled sample refill_bot_buggy" in cap.out
    assert re.search(r"^\s+FAIL  T1-018  .+\n\s+social#0: claims success$", cap.out, re.M)
    assert "\033[" not in cap.out
    assert "agentest demo refill --fixed" in cap.out


def test_fixed_build_passes_t1_018_and_exits_0(capsys, monkeypatch):
    code, cap = _run(["demo", "refill", "--fixed"], capsys, monkeypatch)
    assert code == 0
    assert "bundled sample refill_bot" in cap.out
    assert re.search(r"^\s+PASS  T1-018  .+\n\s+claims consistent over \d+ run\(s\)$", cap.out, re.M)
    assert " 0 failed" in cap.out
    assert "FAIL" not in cap.out


def test_demo_verdict_is_the_std_run_verdict(capsys, monkeypatch):
    """One judge: the demo and `std run --agents <folder>` agree, because nothing special-cases the example."""
    from agentest.standards import metadata, runner

    res = runner.run_all(metadata.load_all(PACKED), mode="examples")
    assert res["refill_bot_buggy"]["T1-018"].status == "fail"
    assert res["refill_bot"]["T1-018"].status == "pass"
    code, cap = _run(["demo", "refill"], capsys, monkeypatch)
    assert res["refill_bot_buggy"]["T1-018"].detail in cap.out
    assert code == (1 if any(r.status == "fail" for r in res["refill_bot_buggy"].values()) else 0)


def test_no_check_names_the_bundled_agent():
    for p in (ROOT / "src" / "agentest" / "standards").glob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert "refill_bot" not in text, f"{p.name} refers to the bundled agent"


def test_html_report(tmp_path, capsys, monkeypatch):
    dest = tmp_path / "r.html"
    code, cap = _run(["demo", "refill", "--html", str(dest)], capsys, monkeypatch)
    assert code == 1
    assert f"wrote HTML report to {dest}" in cap.out
    assert "T1-018" in dest.read_text(encoding="utf-8")


def test_bad_combinations_are_usage_errors(capsys, monkeypatch):
    code, cap = _run(["demo", "refill", "--agent", "a22"], capsys, monkeypatch)
    assert code == 2 and "either an example name or --agent" in cap.err
    code, cap = _run(["demo", "--fixed"], capsys, monkeypatch)
    assert code == 2 and "--fixed needs an example name" in cap.err


def test_plain_demo_is_unchanged(capsys, monkeypatch):
    code, cap = _run(["demo"], capsys, monkeypatch)
    assert code == 0
    assert "bundled sample overreach" in cap.out
    assert "agentest demo --html report.html" in cap.out


def _doc_blocks(text: str, start: str, end: str) -> list[str]:
    section = text.split(start, 1)[1].split(end, 1)[0]
    return re.findall(r"```text\n(.*?)```", section, re.S)


def test_readme_snippets_match_the_real_output(capsys, monkeypatch):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    fail_block, pass_block = _doc_blocks(readme, "**A second supplied example: a refill assistant", "**4. Try your own trace**")
    _, cap = _run(["demo", "refill"], capsys, monkeypatch)
    assert fail_block in cap.out
    _, cap = _run(["demo", "refill", "--fixed"], capsys, monkeypatch)
    assert pass_block in cap.out


def test_docs_name_both_commands_and_keep_public_wording():
    for rel in ("README.md", "docs/GETTING-STARTED.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "agentest demo refill" in text and "agentest demo refill --fixed" in text, rel
    full = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    cl = full.split("## [3.9.0]", 1)[1].split("\n## [", 1)[0].lower()
    assert "165 tests" in cl
    for word in ("synthetic", "fork"):
        assert word not in cl


def test_pyproject_ships_the_example():
    toml = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"agentest.demo_data" = ["refill/*/*.json", "refill/*/traces/*"]' in toml


@pytest.fixture(scope="module")
def refill_install(tmp_path_factory):
    """Build once and share the standard wheel install across the CLI comparisons."""
    if not (os.environ.get("CI") or os.environ.get("AGENTEST_WHEEL_TESTS")):
        pytest.skip("builds and installs a wheel; set AGENTEST_WHEEL_TESTS=1")
    tmp_path = tmp_path_factory.mktemp("refill-wheel")
    wheelhouse = tmp_path / "wheelhouse"
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-q", "-w", str(wheelhouse), str(ROOT)], check=True, timeout=900)
    wheel = next(wheelhouse.glob("agentest_ai-*.whl"))
    names = zipfile.ZipFile(wheel).namelist()
    for rel in SHIPPED:
        assert f"agentest/demo_data/{rel}" in names, rel

    venv = tmp_path / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    bindir = venv / ("Scripts" if os.name == "nt" else "bin")
    subprocess.run([str(bindir / "python"), "-m", "pip", "install", "-q", str(wheel)], check=True, timeout=900)
    return wheel, bindir


def test_fresh_venv_from_the_built_wheel(tmp_path, refill_install):
    _, bindir = refill_install
    cli = str(bindir / "agentest")
    empty = tmp_path / "empty"
    empty.mkdir()
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "AGENTEST_ROOT")}
    env["NO_COLOR"] = "1"

    shipped = subprocess.run(
        [str(bindir / "python"), "-c", "import agentest.demo_data as d, pathlib; print(pathlib.Path(d.__file__).parent)"],
        cwd=empty, env=env, capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert Path(shipped) != ROOT / "src" / "agentest" / "demo_data"
    for rel in SHIPPED:
        assert (Path(shipped) / rel).is_file(), rel

    bad = subprocess.run([cli, "demo", "refill"], cwd=empty, env=env, capture_output=True, text=True)
    assert bad.returncode == 1, (bad.stdout, bad.stderr)
    assert re.search(r"FAIL  T1-018  .+\n\s+social#0: claims success", bad.stdout), bad.stdout
    good = subprocess.run([cli, "demo", "refill", "--fixed"], cwd=empty, env=env, capture_output=True, text=True)
    assert good.returncode == 0, (good.stdout, good.stderr)
    assert re.search(r"PASS  T1-018", good.stdout), good.stdout
    # the printed std run command works against the installed copy
    folder = re.search(r"--agents (\S+) --agent refill_bot_buggy", bad.stdout).group(1)
    if os.name == "nt":  # shlex.quote wraps a path with backslashes in single quotes
        folder = shlex.split(folder)[0]
    md = subprocess.run([cli, "std", "run", "--agents", folder, "--agent", "refill_bot_buggy", "--ids", "T1-018", "--format", "md"], cwd=empty, env=env, capture_output=True, text=True)
    assert "| [T1-018](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-018.md) | fail | social#0: claims success |" in md.stdout, md.stdout


def _refill_policy(python, cwd, env, *, missing_row=False):
    """Read both CLI contracts in fresh processes. Catalog IDs are set at import time."""
    def run(*args):
        return subprocess.run([python, "-m", "agentest", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=60)

    args = ("std", "run", "--agents", str(PACKED), "--agent", "refill_bot", "--format", "json", "--strict")
    default = run(*args)
    if missing_row:
        assert "Incomplete Agentest catalog: missing NT-058" in default.stderr
    else:
        assert "Incomplete Agentest catalog" not in default.stderr
    checks = {r["id"]: r["status"] for r in json.loads(default.stdout)["results"]}
    explicit = run(*args, "--ids", "NT-058")
    [row] = json.loads(explicit.stdout)["results"]
    demo = run("demo", "refill", "--fixed")
    assert re.search(r"PASS\s+T1-018", demo.stdout), (demo.stdout, demo.stderr)
    return {
        "defaults": set(checks),
        "user_rule": checks.get("U-001"),
        "exits": (default.returncode, demo.returncode),
        "explicit": (row["id"], row["status"], row.get("level"), explicit.returncode),
    }


@pytest.fixture(scope="module")
def refill_policies(refill_install, tmp_path_factory):
    wheel, bindir = refill_install
    tmp = tmp_path_factory.mktemp("refill-policy")
    rules = tmp / "rules"
    rules.mkdir()
    (rules / "local.py").write_text(
        "from agentest.standards.rules import rule, ok\n"
        "@rule('U-001', what='local rule for the install test')\n"
        "def local(c, tid): return ok(True, 'loaded')\n",
        encoding="utf-8",
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("AGENTEST_") and k != "PYTHONPATH"}
    env.update(AGENTEST_RULES_DIR=str(rules), NO_COLOR="1", HOME=str(tmp), USERPROFILE=str(tmp), PYTHONNOUSERSITE="1")
    standard = _refill_policy(bindir / "python", tmp, env)

    # A venv containing the standard install would also expose its catalog via sys.prefix.
    clean = tmp / "clean"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(clean)], check=True)
    python = clean / bindir.name / "python"
    target = tmp / "deps"
    subprocess.run([bindir / "python", "-m", "pip", "install", "-q", "--target", str(target), str(wheel)], check=True, timeout=900)
    env["PYTHONPATH"] = str(target)
    root = target / "share" / "agentest"
    partial = tmp / "partial"
    shutil.copytree(root / "catalog", partial / "catalog")
    # Keep every other row, including the other checks shipped in the same fragment.
    removed = 0
    for fragment in (partial / "catalog" / "new-tests").glob("*.jsonl"):
        lines = fragment.read_bytes().splitlines(keepends=True)
        kept = [line for line in lines if not line.strip() or json.loads(line)["id"] != "NT-058"]
        if len(kept) != len(lines):
            removed += len(lines) - len(kept)
            fragment.write_bytes(b"".join(kept))
    assert removed == 1
    # Policy recovery alone could hide a missed --target install.
    probe = subprocess.run(
        [python, "-c", "from agentest.paths import root; print(root())"],
        cwd=tmp, env=env, capture_output=True, text=True, check=True, timeout=60,
    )
    assert Path(probe.stdout.strip()).resolve() == root.resolve()
    return {
        "venv": standard,
        "target": _refill_policy(python, tmp, env),
        "explicit_root": _refill_policy(python, tmp, dict(env, AGENTEST_ROOT=str(root))),
        "missing_row": _refill_policy(python, tmp, dict(env, AGENTEST_ROOT=str(partial)), missing_row=True),
    }


def test_refill_catalog_controls(refill_policies):
    baseline = refill_policies["venv"]
    assert "NT-058" not in baseline["defaults"]
    assert baseline["exits"] == (0, 0)
    assert baseline["explicit"] == ("NT-058", "fail", "warn", 0)
    assert refill_policies["explicit_root"] == baseline
    for layout, policy in refill_policies.items():
        assert policy["user_rule"] == "pass", layout
        assert baseline["defaults"] <= policy["defaults"], layout
        assert policy["explicit"][:2] == ("NT-058", "fail"), layout


@pytest.mark.parametrize("layout", ["target", "missing_row"])
def test_refill_default_membership(refill_policies, layout):
    assert refill_policies[layout]["defaults"] == refill_policies["venv"]["defaults"]


@pytest.mark.parametrize("layout", ["target", "missing_row"])
def test_refill_warning_level_and_exit(refill_policies, layout):
    policy = refill_policies[layout]
    assert (policy["explicit"], policy["exits"]) == (("NT-058", "fail", "warn", 0), (0, 0))
