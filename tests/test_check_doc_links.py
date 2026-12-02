"""Tests for scripts/check_doc_links.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_doc_links.py"


def _run_checker(*paths: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *(str(p) for p in paths)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_clean_relative_links_pass(tmp_path: Path) -> None:
    target = tmp_path / "target.md"
    target.write_text("# Target\n", encoding="utf-8")
    doc = tmp_path / "guide.md"
    doc.write_text(
        "See [target](target.md) and [anchor](target.md#section) and [ext](https://example.invalid).\n"
        "```markdown\n"
        "[ignored](does-not-exist.md)\n"
        "```\n",
        encoding="utf-8",
    )
    proc = _run_checker(tmp_path)
    assert proc.returncode == 0
    assert proc.stdout == ""


def test_broken_relative_link_fails_with_file_and_line(tmp_path: Path) -> None:
    doc = tmp_path / "broken.md"
    doc.write_text("# Guide\n\nSee [missing](missing-page.md#top).\n", encoding="utf-8")
    proc = _run_checker(tmp_path)
    assert proc.returncode == 1
    assert f"{doc}:3:" in proc.stdout
    assert "missing-page.md#top" in proc.stdout
