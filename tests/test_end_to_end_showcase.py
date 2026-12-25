"""The end-to-end showcase (examples/end-to-end/) still reproduces: clean run with 0 n/a, broken run caught."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests._bash import BASH

ROOT = Path(__file__).resolve().parents[1]
SHOWCASE = ROOT / "examples" / "end-to-end"


@pytest.mark.skipif(BASH is None, reason="bash is not available")
def test_end_to_end_showcase_reproduces():
    env = dict(os.environ)
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    proc = subprocess.run([BASH, str(SHOWCASE / "run.sh")], cwd=SHOWCASE, env=env,
                          capture_output=True, text=True, timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "clean trace: " in proc.stdout and "all pass, 0 fail, 0 n/a" in proc.stdout
    assert "broken trace: caught by T2-004, T2-012, T6-005" in proc.stdout
