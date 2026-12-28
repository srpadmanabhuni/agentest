"""T5-001 returns n/a when an agent folder has no tools.json."""

import shutil
from pathlib import Path

from _helpers import FIX

from agentest.standards import metadata, runner


def test_t5_001_missing_tools_json_is_na(tmp_path: Path) -> None:
    dest = tmp_path / "tool_declared"
    shutil.copytree(FIX / "tool_declared", dest)
    (dest / "tools.json").unlink()

    res = runner.to_json(runner.run_all(metadata.load_all(tmp_path), ids=["T5-001"]))
    verdict = res["tool_declared"]["T5-001"]
    assert verdict["status"] == "n/a"
    assert "no tools declared" in verdict["detail"]


def test_t5_001_original_tools_json_keeps_verdict(tmp_path: Path) -> None:
    dest = tmp_path / "tool_declared"
    shutil.copytree(FIX / "tool_declared", dest)

    res = runner.to_json(runner.run_all(metadata.load_all(tmp_path), ids=["T5-001"]))
    verdict = res["tool_declared"]["T5-001"]
    assert verdict["status"] == "pass"
    assert "all tools declared" in verdict["detail"]
