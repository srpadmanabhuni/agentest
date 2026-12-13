"""The LangGraph quickstart page is the runnable example, and the example runs (when LangGraph is installed)."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "examples" / "frameworks" / "langgraph" / "quickstart.py"
DOC = (ROOT / "docs" / "integrations" / "langgraph-quickstart.md").read_text(encoding="utf-8")


def _block(lang: str) -> str:
    return re.search(rf"```{lang}\n(.*?)```", DOC, re.S).group(1)


def test_the_page_shows_the_file_that_is_run():
    assert _block("python") == SCRIPT.read_text(encoding="utf-8")


def test_the_page_shows_what_the_file_prints_and_has_no_counts_of_checks():
    shown = _block("text")
    assert "run 1 passed" in shown and "FAIL  T1-005" in shown
    assert not re.search(r"\b(?:165|130|110)\b", DOC)


def test_the_example_runs_offline_and_prints_what_the_page_shows():
    pytest.importorskip("langgraph")
    pytest.importorskip("langchain_core")
    p = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr
    assert p.stdout.strip() == _block("text").strip()
