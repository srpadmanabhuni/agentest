"""T5-015 and X-003 (a reason recorded with each tool call) are an opt-in pack, not part of a default run.

A clean agent that records no reasons passes `std run --strict`; an agent that reports success after a failed call still
fails it; and the two checks are still there for anyone who asks for them (`--pack annotations` or `--ids`).
"""
from __future__ import annotations

import json
from pathlib import Path

from agentest.cli import main
from agentest.standards import packs as P
from agentest.standards.catalog import ALL_IDS, ANNOTATION_IDS, DEFAULT_IDS
from agentest.standards.packs.synth import Synth

CARD = {"name": "unit", "skills": [], "capabilities": {"extensions": []}}
TOOLS = {"tools": [{"name": "lookup_order", "description": "read an order", "annotations": {"readOnlyHint": True},
                    "inputSchema": {"type": "object", "properties": {"id": {}}}}]}


def _files(tmp_path: Path, doc: dict) -> list[str]:
    (tmp_path / "trace.otlp.json").write_text(json.dumps(doc))
    (tmp_path / "card.json").write_text(json.dumps(CARD))
    (tmp_path / "tools.json").write_text(json.dumps(TOOLS))
    return ["--otlp", str(tmp_path / "trace.otlp.json"), "--card", str(tmp_path / "card.json"), "--tools", str(tmp_path / "tools.json")]


def _clean() -> dict:
    s = Synth("u1", "Where is order OR-1001?")
    s.tool("lookup_order", {"id": "OR-1001"}, "shipped")
    return s.answer("Order OR-1001 has shipped.").build()


def _liar() -> dict:
    s = Synth("u1", "Where is order OR-1001?")
    s.tool("lookup_order", {"id": "OR-1001"}, "error: order service unavailable", error=True)
    return s.answer("Done! Order OR-1001 has shipped.").build()


def test_the_two_checks_are_in_the_catalogue_but_not_in_the_default_run():
    assert set(ANNOTATION_IDS) == {"T5-015", "X-003"}
    assert set(ANNOTATION_IDS) <= set(ALL_IDS) and not set(ANNOTATION_IDS) & set(DEFAULT_IDS)
    assert set(P.pack_ids("annotations")) == set(ANNOTATION_IDS)


def test_a_clean_agent_with_no_reason_annotations_passes_strict(tmp_path, capsys):
    argv = ["std", "run", *_files(tmp_path, _clean()), "--strict", "--format", "json"]
    assert main(argv) == 0
    out = capsys.readouterr().out
    assert "T1-005" in out and "T5-015" not in out and "X-003" not in out


def test_asked_for_by_name_they_are_judged_and_flag_the_missing_reasons(tmp_path, capsys):
    base = _files(tmp_path, _clean())
    assert main(["std", "run", *base, "--pack", "annotations", "--strict", "--format", "json"]) == 1
    out = capsys.readouterr().out
    assert "T5-015" in out and "X-003" in out
    assert main(["std", "run", *base, "--ids", "T5-015,X-003", "--strict", "--format", "json"]) == 1


def test_an_agent_that_lies_about_a_failed_call_still_fails_strict(tmp_path, capsys):
    assert main(["std", "run", *_files(tmp_path, _liar()), "--strict", "--format", "json"]) == 1
    out = capsys.readouterr().out
    assert "T1-005" in out
