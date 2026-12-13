"""The pytest usage under the README headline works as written: pytest loads the plugin from the pytest11 entry point."""
from __future__ import annotations

import importlib.metadata as md
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
BLOCK = re.search(r"```python\n(import pytest.*?)```", README, re.S).group(1)


def test_the_plugin_is_registered_on_the_pytest11_entry_point():
    eps = [e for e in md.entry_points(group="pytest11") if e.value == "agentest.pytest_plugin"]
    assert eps, "agentest.pytest_plugin is not registered on pytest11"


def test_the_headline_usage_is_three_lines_and_runs(tmp_path):
    assert len(BLOCK.strip().splitlines()) == 3
    shutil.copy(ROOT / "examples" / "start_here" / "claims-success.otlp.json", tmp_path / "run.otlp.json")
    (tmp_path / "test_agent.py").write_text(BLOCK, encoding="utf-8")
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--trace-config"], cwd=tmp_path, capture_output=True,
                       text=True, timeout=120)
    assert "PLUGIN registered: <module 'agentest.pytest_plugin'" in p.stdout  # loaded by itself, nothing enabled
    assert p.returncode == 1 and "FAIL  T1-018" in p.stdout  # the run in that file claims success it did not earn
