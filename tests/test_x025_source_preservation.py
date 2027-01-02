"""Opt-in source-preservation check for explicitly attributed synthetic combine evidence."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import jsonschema
import pytest

from agentest.standards import rules
from agentest.standards.aliases import resolve_alias
from agentest.standards.catalog import ALL_IDS, DEFAULT_IDS, EXPERIMENTAL_IDS
from agentest.standards.metadata import Agent
from agentest.standards.otel import from_otlp
from agentest.standards.packs import pack_rules

FIXTURES = Path(__file__).parent / "fixtures" / "contribute" / "recursive_source_preservation"
SCHEMA = Path(__file__).parents[1] / "src" / "agentest" / "standards" / "schemas" / "trace-format.schema.json"
AGENT = Agent("fictional", Path("."), {"skills": []}, {}, {})
REQUIRED = "agentest.recursive.required_source_urls"
ANSWER = "agentest.recursive.answer_source_urls"
CITATIONS = "agentest.recursive.citation_source_urls"
OUTPUT = "gen_ai.output.messages"
REFUND = "https://docs.example.invalid/refund"


def _doc(name="pass-answer-only"):
    return json.loads((FIXTURES / f"{name}.otlp.json").read_text(encoding="utf-8"))


def _run(name="pass-answer-only"):
    return from_otlp(_doc(name))


def _status(*runs):
    return rules.evaluate(AGENT, list(runs), ids=["X-025"])["X-025"].status


def _combine(run):
    return next(s for s in run.spans if REQUIRED in s["attrs"])


def _output(text):
    return json.dumps([{"role": "assistant", "parts": [{"type": "text", "content": text}]}])


@pytest.mark.parametrize("name,expected", [
    ("pass-answer-only", "pass"), ("pass-citation-only", "pass"), ("pass-union", "pass"),
    ("fail-required-link-dropped", "fail"), ("fail-empty-observed", "fail"),
    ("na-missing-citation", "n/a"), ("na-malformed-citation", "n/a"), ("na-no-requirement", "n/a"),
    ("na-unfinished-combine", "n/a"), ("na-ambiguous-combine", "n/a"),
    ("na-answer-url-removed", "n/a"), ("na-answer-prefix-longer-path", "n/a"),
    ("na-answer-prefix-query", "n/a"), ("na-answer-prefix-fragment", "n/a"),
    ("na-answer-url-contradiction-citation-present", "n/a"), ("pass-exact-delimited-url", "pass"),
    ("na-attached-punctuation-unresolved", "n/a"), ("pass-structured-citation-no-literal", "pass"),
    ("pass-multiple-exact-tokens", "pass"),
])
def test_mapped_discussion_fixtures(name, expected):
    doc = _doc(name)
    errors = list(jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text())).iter_errors(doc))
    if name == "na-unfinished-combine":
        assert len(errors) == 1 and "endTimeUnixNano" in errors[0].message
    else:
        assert not errors
    run = from_otlp(doc)
    assert not run.tools
    assert _status(run) == expected


def test_root_only_literal_is_not_combine_evidence():
    doc = _doc()
    combine = doc["resourceSpans"][0]["scopeSpans"][0]["spans"][1]
    combine["attributes"] = [a for a in combine["attributes"] if a["key"] != OUTPUT]
    run = from_otlp(doc)
    assert REFUND in run.answer
    assert _status(run) == "n/a"


@pytest.mark.parametrize("text,expected", [
    (f"See {REFUND}", "pass"), (f"See <{REFUND}> now", "pass"),
    (f'See "{REFUND}" now', "pass"), (f"See `{REFUND}` now", "pass"),
    (f"See [{REFUND}](https://docs.example.invalid/delivery)", "n/a"),
    (f'See https://docs.example.invalid/delivery?next="{REFUND}"', "n/a"),
    (f"See {REFUND}.", "n/a"), (f"See {REFUND}/extra", "n/a"),
    (f"See <{REFUND}`", "n/a"),
])
def test_exact_literal_token_boundaries(text, expected):
    run = _run()
    _combine(run)["attrs"][OUTPUT] = _output(text)
    assert _status(run) == expected


@pytest.mark.parametrize("value", [None, {}, "[]", [False], ["not-a-url"], ["http://"], ["https://example.invalid/a b"]])
def test_malformed_required_values_are_na(value):
    run = _run()
    _combine(run)["attrs"][REQUIRED] = value
    assert _status(run) == "n/a"


@pytest.mark.parametrize("value", [None, "not-json", "[]", '[{"role":"user","parts":[]}]',
                                   '[{"role":"assistant","parts":[{"type":"text","content":2}]}]'])
def test_bad_output_mapping_is_na(value):
    run = _run()
    _combine(run)["attrs"][OUTPUT] = value
    assert _status(run) == "n/a"


def test_missing_and_ambiguous_span_identity():
    run = _run()
    _combine(run)["id"] = ""
    assert _status(run) == "n/a"
    run = _run()
    duplicate = copy.deepcopy(_combine(run))
    duplicate["attrs"] = {}
    run.spans.append(duplicate)
    assert _status(run) == "n/a"


def test_failed_or_unfinished_combine_is_na():
    for key, value in [("error", True), ("pack_error", True), ("end_recorded", False)]:
        run = _run()
        _combine(run)[key] = value
        assert _status(run) == "n/a"


def test_partial_competing_combine_evidence_is_ambiguous():
    run = _run()
    duplicate = copy.deepcopy(_combine(run))
    duplicate.update(id="other", attrs={CITATIONS: []})
    run.spans.append(duplicate)
    assert _status(run) == "n/a"


def test_missing_answer_declarations_not_same_as_empty():
    run = _run("pass-citation-only")
    del _combine(run)["attrs"][ANSWER]
    assert _status(run) == "n/a"


def test_same_named_unmarked_span_does_not_supply_evidence():
    run = _run()
    duplicate = copy.deepcopy(_combine(run))
    duplicate.update(id="other", attrs={OUTPUT: _output(REFUND)})
    run.spans.append(duplicate)
    del _combine(run)["attrs"][OUTPUT]
    assert _status(run) == "n/a"


def test_explicit_citation_without_literal_remains_valid():
    run = _run("pass-citation-only")
    del _combine(run)["attrs"][OUTPUT]
    assert _status(run) == "pass"


def test_mixed_runs_and_opt_in_registration():
    assert _status(_run(), _run()) == "pass"
    assert _status(_run(), _run("na-no-requirement")) == "n/a"
    assert _status(_run("fail-empty-observed"), _run("na-no-requirement")) == "fail"
    assert "X-025" in EXPERIMENTAL_IDS
    assert "X-025" not in DEFAULT_IDS
    assert "X-025" not in ALL_IDS
    assert "X-025" not in rules.default_rule_ids()
    assert "X-025" not in rules.RULES
    assert "X-025" not in pack_rules()
    assert resolve_alias("combine-preserves-required-sources") == "X-025"


@pytest.mark.parametrize("url,expected", [
    ("https://docs.example.invalid/refund%ZZ", "n/a"),
    ("https://docs.example.invalid/refund%2", "n/a"),
    ("https://docs.example.invalid/refund|details", "n/a"),
    ("https://docs.example.invalid/refund%20details", "pass"),
    ("https://docs.example.invalid/refund?lang=en&view=full#terms", "pass"),
])
def test_narrow_uri_syntax(url, expected):
    run = _run()
    attrs = _combine(run)["attrs"]
    attrs[REQUIRED] = attrs[ANSWER] = [url]
    attrs[OUTPUT] = _output(url)
    assert _status(run) == expected
