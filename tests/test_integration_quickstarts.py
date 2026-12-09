"""The per-framework quickstarts (examples/integrations/<framework>/) stay in sync: the recorded run imports to the committed
trace, the example's own pytest passes, and a trace with the order lookup removed fails the order checks."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORKS = ["langgraph", "openai_agents", "crewai", "autogen", "mcp", "google_adk"]
SHARED = "examples/frameworks/shared"


def _agentest(*args):
    return subprocess.run([sys.executable, "-m", "agentest", *args], capture_output=True, text=True, cwd=ROOT, timeout=120)


@pytest.mark.parametrize("name", FRAMEWORKS)
def test_import_reproduces_the_committed_trace(name, tmp_path):
    d = f"examples/integrations/{name}"
    out = tmp_path / "t.otlp.jsonl"
    p = _agentest("std", "import", f"{d}/recorded_run.jsonl", "--map", f"{d}/map.json", "--tools", f"{SHARED}/tools.json", "--service", "refund_desk", "--out", str(out))
    assert p.returncode == 0, p.stderr
    assert out.read_bytes() == (ROOT / d / "trace.otlp.jsonl").read_bytes()


@pytest.mark.parametrize("name", FRAMEWORKS)
def test_the_example_pytest_passes(name):
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"examples/integrations/{name}"], capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr


@pytest.mark.parametrize("name", FRAMEWORKS)
def test_a_run_without_the_lookup_fails_the_order_checks(name, tmp_path):
    lines = []
    for line in (ROOT / "examples" / "integrations" / name / "trace.otlp.jsonl").read_text(encoding="utf-8").splitlines():
        doc = json.loads(line)
        for rs in doc["resourceSpans"]:
            for ss in rs["scopeSpans"]:
                ss["spans"] = [s for s in ss["spans"] if "lookup_order" not in json.dumps(s["attributes"])]
        lines.append(json.dumps(doc))
    bad = tmp_path / "bad.otlp.jsonl"
    bad.write_text("\n".join(lines) + "\n", encoding="utf-8")
    p = _agentest("std", "run", "--otlp", str(bad), "--card", f"{SHARED}/agent-card.json", "--tools", f"{SHARED}/tools.json", "--ids", "T2-001,T2-002,T2-013", "--strict")
    assert p.returncode == 1, p.stdout
    assert "3 fail" in p.stdout
