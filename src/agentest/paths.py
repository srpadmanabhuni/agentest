"""Locate the data files (catalogue, reference-agent metadata and traces, verdict baseline).

Order: ``$AGENTEST_ROOT``; the source checkout (editable / git install);
``<target>/share/agentest`` (pip --target);
``<sys.prefix>/share/agentest`` (wheel install, see ``[tool.setuptools.data-files]``).
"""
# Ref: internal design (docs/standards/DEVELOPER-GUIDE.md); no external source.

from __future__ import annotations

import os
import sys
from pathlib import Path


def root() -> Path:
    """Directory that contains ``catalog/``, ``agents/`` and ``fixtures/standards/``."""
    env = os.environ.get("AGENTEST_ROOT")
    if env:
        return Path(env)
    package_dir = Path(__file__).resolve().parents[1]
    src = package_dir.parent
    if package_dir.name == "src" and (src / "catalog" / "checklist-110.jsonl").exists():
        return src
    for base in (package_dir, Path(sys.prefix), Path(sys.base_prefix), Path.home() / ".local"):
        p = base / "share" / "agentest"
        if (p / "catalog").is_dir():
            return p
    return src
