"""A bash that runs, or None. On Windows the first `bash` on PATH is often the WSL stub, which fails without a distro."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def _runs(exe: str) -> bool:
    try:
        return subprocess.run([exe, "-c", "exit 0"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _find() -> str | None:
    git = shutil.which("git")
    candidates = [shutil.which("bash")]
    if git:
        candidates.append(str(Path(git).resolve().parents[1] / "bin" / "bash.exe"))
    return next((c for c in candidates if c and Path(c).is_file() and _runs(c)), None)


BASH = _find()
