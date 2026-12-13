"""The dependency-free verdicts reader in examples/integrations/ works on real output (docs/INTEROP.md)."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
CONSUMER = ROOT / "examples" / "integrations" / "verdicts_consumer.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CONSUMER), *args], capture_output=True, text=True, check=False)


def test_consumer_imports_only_the_standard_library():
    tree = ast.parse(CONSUMER.read_text(encoding="utf-8"))
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    mods |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert mods <= set(sys.stdlib_module_names) | {"__future__"}, mods


def test_consumer_gates_real_output(tmp_path, capsys):
    out = tmp_path / "v.json"
    main(["std", "run", "--otlp", str(ROOT / "examples" / "first_trace" / "trace.otlp.json"), "--format", "json", "--out", str(out)])
    doc = json.loads(out.read_text())
    passing = sorted(r["id"] for r in doc["results"] if r["status"] == "pass")
    assert passing and any(r["status"] != "pass" for r in doc["results"])
    every = _run(str(out))
    assert every.returncode == 1 and "pass=" in every.stdout  # unproven blocking checks fail the gate
    ok = _run(str(out), "--block", ",".join(passing[:2]), "--cases-out", str(tmp_path / "c.jsonl"))
    assert ok.returncode == 0, ok.stdout
    assert len((tmp_path / "c.jsonl").read_text().splitlines()) == len(doc["results"])


def test_consumer_rejects_a_non_conforming_document():
    assert _run(str(ROOT / "tests" / "contract" / "verdicts" / "invalid-empty.json")).returncode == 2
    assert _run(str(ROOT / "tests" / "contract" / "verdicts" / "invalid-duplicate.json")).returncode == 2
