"""The vendored catalogue CSVs must match the sha256 pins in catalog/VERSION (offline)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_catalog_pins_pass() -> None:
    """scripts/check_catalog_pins.py exits 0 on the committed catalogue."""
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_catalog_pins.py")], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "pin check passed" in p.stdout


@pytest.mark.skipif(not shutil.which("git") or not (ROOT / ".git").exists(), reason="needs a git checkout")
def test_pinned_catalogue_files_are_exempt_from_line_ending_conversion() -> None:
    """A CRLF checkout (core.autocrlf=true) must not change the bytes the sha256 pins cover."""
    pinned = [str(p.relative_to(ROOT)) for p in (ROOT / "catalog").glob("*.csv")]
    pinned += [str(p.relative_to(ROOT)) for p in (ROOT / "catalog").glob("*.jsonl")]
    assert pinned
    out = subprocess.run(["git", "check-attr", "text", "--", *pinned], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    unset = [line for line in out.splitlines() if not line.endswith(": text: unset")]
    assert not unset, unset
