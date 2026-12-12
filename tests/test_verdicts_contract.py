"""Conformance corpus for the agentest.verdicts/1 document (docs/INTEROP.md).

The corpus under tests/contract/verdicts/ is what a reader of the document can test against:
valid-*.json must be accepted, invalid-*.json must be rejected. A document is accepted when it
validates against the published schema and keeps the two invariants the contract states but the /1
schema does not enforce: one row per (agent, id), and at least one row.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from agentest.cli import main
from agentest.standards import reports

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "contract" / "verdicts"
SCHEMA_PATH = ROOT / "src" / "agentest" / "standards" / "schemas" / "verdicts.schema.json"
RAW_PREFIX = "https://raw.githubusercontent.com/srpadmanabhuni/agentest/"
VALID = sorted(CORPUS.glob("valid-*.json"))
INVALID = sorted(CORPUS.glob("invalid-*.json"))
TICK = "\x60"


def _schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def contract_errors(doc: dict) -> list[str]:
    """Every reason doc is not a conforming agentest.verdicts/1 document (empty list when it is)."""
    errs = [e.message for e in jsonschema.Draft202012Validator(_schema()).iter_errors(doc)]
    rows = doc.get("results") if isinstance(doc, dict) else None
    if isinstance(rows, list):
        if not rows:
            errs.append("results is empty: a document must carry at least one row")
        keys = [(r.get("agent"), r.get("id")) for r in rows if isinstance(r, dict)]
        dups = sorted({k for k in keys if keys.count(k) > 1}, key=str)
        if dups:
            errs.append(f"duplicate (agent, id) rows: {dups}")
        summary = doc.get("summary")
        if isinstance(summary, dict) and isinstance(summary.get("by_status"), dict):
            recount: dict[str, int] = {}
            for r in rows:
                if isinstance(r, dict):
                    recount[r.get("status")] = recount.get(r.get("status"), 0) + 1
            if {k: v for k, v in summary["by_status"].items() if v} != recount or summary.get("total") != len(rows):
                errs.append("summary disagrees with the rows")
    return errs


def test_schema_is_a_valid_draft_2020_12_document():
    schema = _schema()
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    jsonschema.Draft202012Validator.check_schema(schema)


def test_schema_id_and_emitted_schema_url_are_machine_readable():
    # A github.com/.../blob/... URL serves an HTML page; raw.githubusercontent.com serves the JSON bytes.
    schema = _schema()
    assert schema["$id"].startswith(RAW_PREFIX) and schema["$id"].endswith("/verdicts.schema.json")
    assert "/blob/" not in schema["$id"]
    assert reports.VERDICTS_SCHEMA.startswith(RAW_PREFIX) and "/blob/" not in reports.VERDICTS_SCHEMA


def test_corpus_has_both_kinds():
    assert VALID and INVALID
    statuses = {r["status"] for p in VALID for r in json.loads(p.read_text())["results"]}
    assert statuses == {"pass", "fail", "n/a", "not-run"}, "the valid corpus must cover all four statuses"
    assert any("trials" in json.loads(p.read_text()) for p in VALID)


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.name)
def test_every_valid_fixture_is_accepted(path):
    assert contract_errors(json.loads(path.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize("path", INVALID, ids=lambda p: p.name)
def test_every_invalid_fixture_is_rejected(path):
    assert contract_errors(json.loads(path.read_text(encoding="utf-8"))), f"{path.name} must be rejected"


def test_status_vocabulary_is_closed():
    assert set(_schema()["properties"]["results"]["items"]["properties"]["status"]["enum"]) == {"pass", "fail", "n/a", "not-run"}


def _cli_json(capsys, argv: list[str]) -> dict:
    capsys.readouterr()
    main(argv)
    return json.loads(capsys.readouterr().out)


def test_real_cli_output_conforms(capsys):
    doc = _cli_json(capsys, ["std", "run", "--otlp", str(ROOT / "examples" / "first_trace" / "trace.otlp.json"), "--format", "json"])
    assert doc["schema"] == reports.SCHEMA_ID and doc["$schema"] == reports.VERDICTS_SCHEMA
    assert contract_errors(doc) == []


def test_real_cli_output_over_agent_dirs_conforms(capsys):
    doc = _cli_json(capsys, ["std", "run", "--agents", str(ROOT / "examples" / "agnostic_demo" / "agents"), "--format", "json"])
    assert contract_errors(doc) == []


def test_reader_contract_page_names_identifier_and_schema():
    page = (ROOT / "docs" / "INTEROP.md").read_text(encoding="utf-8")
    assert "agentest.verdicts/1" in page
    assert "src/agentest/standards/schemas/verdicts.schema.json" in page
    for status in ("pass", "fail", "n/a", "not-run"):
        assert TICK + status + TICK in page
