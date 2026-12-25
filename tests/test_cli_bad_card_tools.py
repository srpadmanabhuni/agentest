"""`--card` and `--tools` files with the wrong shape give a message and exit 2, not a traceback."""
import json
from pathlib import Path

import pytest

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "examples" / "first_trace" / "trace.otlp.json"


@pytest.mark.parametrize(
    "flag, text, message",
    [
        ("--card", "[]", "must hold a JSON object, not an array"),
        ("--tools", '[{"name": "search"}]', "must hold a JSON object, not an array"),
        ("--tools", '"search"', "must hold a JSON object, not a single value"),
        ("--tools", '{"tools": {"name": "search"}}', "tools file must be a JSON object with a tools array"),
        ("--tools", '{"tools": ["search"]}', "each tool must be an object with a name"),
        ("--tools", '{"tools": [{"description": "no name"}]}', "each tool must be an object with a name"),
    ],
)
def test_wrong_shape_is_reported(tmp_path, capsys, monkeypatch, flag, text, message):
    monkeypatch.chdir(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_text(text, encoding="utf-8")
    assert main(["std", "run", "--otlp", str(TRACE), flag, str(bad)]) == 2
    out = capsys.readouterr().out
    assert "bad.json" in out
    assert message in out


def test_utf16_file_is_reported(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bad = tmp_path / "tools.json"
    bad.write_text(json.dumps({"tools": []}), encoding="utf-16")
    assert main(["scan", str(TRACE), "--tools", str(bad)]) == 2
    assert "is not UTF-8 text" in capsys.readouterr().out
