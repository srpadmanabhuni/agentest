"""The experimental selected-branch check uses owner-approved fictional traces."""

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

FIXTURES = Path(__file__).parent / "fixtures" / "contribute" / "lats_selected_branch"
SELECTION = "agentest.lats.selected_branch_span_id"
EVENT = "agentest.lats.branch_evaluation"
CRITERION = "agentest.lats.criterion"
VERDICT = "agentest.lats.verdict"
RESULT = "gen_ai.tool.call.result"
AGENT = Agent("fictional", Path("."), {"skills": []}, {}, {})


def _doc(name="event-pass"):
    return json.loads((FIXTURES / f"{name}.otlp.json").read_text(encoding="utf-8"))


def _run(name="event-pass"):
    return from_otlp(_doc(name))


def _status(*runs):
    return rules.evaluate(AGENT, list(runs), ids=["X-024"])["X-024"].status


def _root(run):
    return next(span for span in run.spans if span["root"])


def _branch(run):
    selected = _root(run)["attrs"][SELECTION]
    return next(span for span in run.spans if span["id"] == selected)


def _tool(run, branch_id=None):
    return next(span for span in run.spans if span["op"] == "execute_tool"
                and span["parent"] == (branch_id or _branch(run)["id"]))


def _event(run):
    return next(event for event in _branch(run)["events"] if event["name"] == EVENT)


@pytest.mark.parametrize(
    "name,expected",
    [
        ("event-pass", "pass"),
        ("event-fail", "fail"),
        ("event-na-conflicting-evaluation", "n/a"),
        ("event-na-missing-evaluation", "n/a"),
        ("event-na-missing-selected-tool", "n/a"),
        ("event-na-missing-selection", "n/a"),
        ("event-na-unresolved-selection", "n/a"),
    ],
)
def test_owner_approved_fictional_fixtures(name, expected):
    run = _run(name)
    result = rules.evaluate(AGENT, [run], ids=["T1-001", "X-024"])
    assert result["T1-001"].status == "pass"
    assert result["X-024"].status == expected


@pytest.mark.parametrize("reverse_roots", [False, True])
@pytest.mark.parametrize("fragment", [False, True])
def test_competing_roots_are_na_in_either_export_order(reverse_roots, fragment):
    doc = _doc()
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    root, branch_b = spans[0], spans[2]
    other_root = copy.deepcopy(root)
    other_root["spanId"] = "0000000000000006"
    if fragment:
        root["parentSpanId"] = "0000000000000007"
        other_root["parentSpanId"] = "0000000000000008"
    next(attr for attr in other_root["attributes"] if attr["key"] == SELECTION)["value"]["stringValue"] = branch_b["spanId"]
    branch_b["parentSpanId"] = other_root["spanId"]
    spans[:1] = [other_root, root] if reverse_roots else [root, other_root]

    schema = Path(__file__).resolve().parents[1] / "src/agentest/standards/schemas/trace-format.schema.json"
    jsonschema.Draft202012Validator(json.loads(schema.read_text(encoding="utf-8"))).validate(doc)
    run = from_otlp(doc)
    assert sum(not span.get("parent") for span in run.spans) == (0 if fragment else 2)
    assert sum(bool(span.get("root")) for span in run.spans) == 1
    result = rules.evaluate(AGENT, [run], ids=["T1-001", "X-024"])
    assert result["T1-001"].status == "pass"
    assert result["X-024"].status == "n/a"


def test_single_fragment_root_with_unrecorded_parent_remains_valid():
    doc = _doc()
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    spans[0]["parentSpanId"] = "0000000000000007"
    run = from_otlp(doc)
    assert _root(run)["parent"] == "0000000000000007"
    assert not any(not span.get("parent") for span in run.spans)
    assert _status(run) == "pass"


def _parentless_rollup_doc(name="event-pass", rollup_first=True, earlier=False):
    doc = _doc(name)
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    root = spans[0]
    rollup = copy.deepcopy(spans[3])
    rollup.update(spanId="0000000000000006", parentSpanId="",
                  startTimeUnixNano=str(int(root["startTimeUnixNano"]) - int(earlier)))
    rollup["attributes"].append({"key": "agentest.span.rollup", "value": {"boolValue": True}})
    spans[:1] = [rollup, root] if rollup_first else [root, rollup]
    return doc


@pytest.mark.parametrize("name,expected", [("event-pass", "pass"), ("event-fail", "fail")])
@pytest.mark.parametrize("rollup_first", [False, True])
@pytest.mark.parametrize("earlier", [False, True])
def test_discarded_parentless_rollup_does_not_create_root_ambiguity(name, expected, rollup_first, earlier):
    doc = _parentless_rollup_doc(name, rollup_first, earlier)
    schema = Path(__file__).resolve().parents[1] / "src/agentest/standards/schemas/trace-format.schema.json"
    jsonschema.Draft202012Validator(json.loads(schema.read_text(encoding="utf-8"))).validate(doc)
    run = from_otlp(doc)
    assert [span["id"] for span in run.rollups] == ["0000000000000006"]
    assert sum(not span.get("parent") for span in run.spans) == 1
    assert sum(bool(span.get("root")) for span in run.spans) == int(not (rollup_first or earlier))
    result = rules.evaluate(AGENT, [run], ids=["T1-001", "X-024"])
    # The reported equal-start case preserves the run verdict. Other
    # start times may change importer-level signals, outside X-024.
    if not earlier:
        assert result["T1-001"].status == "pass"
    assert result["X-024"].status == expected


def test_missing_root_marker_without_discarded_rollup_is_na():
    run = _run()
    _root(run)["root"] = False
    assert not run.rollups
    assert _status(run) == "n/a"


def test_unrelated_later_rollup_does_not_explain_missing_root_marker():
    doc = _parentless_rollup_doc(rollup_first=False)
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    spans[1]["startTimeUnixNano"] = str(int(spans[0]["startTimeUnixNano"]) + 1)
    run = from_otlp(doc)
    assert run.rollups[0]["t0"] != run.t0
    _root(run)["root"] = False
    assert _status(run) == "n/a"


def test_discarded_rollup_does_not_resolve_multiple_retained_roots():
    doc = _parentless_rollup_doc()
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    other_root = copy.deepcopy(spans[1])
    other_root["spanId"] = "0000000000000007"
    spans.append(other_root)
    run = from_otlp(doc)
    assert not any(span.get("root") for span in run.spans)
    assert sum(not span.get("parent") for span in run.spans) == 2
    assert _status(run) == "n/a"


def test_discarded_rollup_does_not_infer_unmarked_fragment_root():
    doc = _parentless_rollup_doc()
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    spans[1]["parentSpanId"] = "0000000000000007"
    run = from_otlp(doc)
    assert not any(span.get("root") or not span.get("parent") for span in run.spans)
    assert _status(run) == "n/a"


def test_explicit_root_remains_preferred_over_discarded_orphan():
    doc = _doc()
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    spans[2]["parentSpanId"] = "0000000000000007"
    assert _status(from_otlp(doc)) == "pass"


def test_fragment_root_does_not_confuse_child_of_discarded_rollup_for_root():
    doc = _doc()
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    root, branch_b = spans[0], spans[2]
    root["parentSpanId"] = "0000000000000007"
    rollup = copy.deepcopy(spans[3])
    rollup.update(spanId="0000000000000006", parentSpanId=root["spanId"])
    rollup["attributes"].append({"key": "agentest.span.rollup", "value": {"boolValue": True}})
    spans.append(rollup)
    branch_b["parentSpanId"] = rollup["spanId"]
    run = from_otlp(doc)
    assert [span["id"] for span in run.rollups] == [rollup["spanId"]]
    assert _status(run) == "pass"


def test_pass_fail_fixtures_differ_only_in_selected_span_id():
    passed, failed = _doc(), _doc("event-fail")
    def selection(doc):
        return next(attr for resource in doc["resourceSpans"] for scope in resource["scopeSpans"]
                    for span in scope["spans"] for attr in span["attributes"] if attr["key"] == SELECTION)
    assert selection(passed)["value"] != selection(failed)["value"]
    selection(passed)["value"] = copy.deepcopy(selection(failed)["value"])
    assert passed == failed


@pytest.mark.parametrize("value", [False, 0, [], {}, "[]", "{}", "false", "0"])
def test_recorded_false_zero_and_empty_container_are_evidence(value):
    run = _run()
    _tool(run)["attrs"][RESULT] = value
    assert _status(run) == "pass"


@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_tool_result_is_na_even_if_sibling_has_evidence(value):
    run = _run()
    _tool(run)["attrs"][RESULT] = value
    assert _status(run) == "n/a"


def test_missing_result_key_is_na():
    run = _run()
    del _tool(run)["attrs"][RESULT]
    assert _status(run) == "n/a"


def test_nested_selected_tool_span_is_attributable():
    run = _run()
    branch, tool = _branch(run), _tool(run)
    intermediate = copy.deepcopy(branch)
    intermediate.update(id="nested", parent=branch["id"], events=[])
    tool["parent"] = intermediate["id"]
    run.spans.append(intermediate)
    assert _status(run) == "pass"


def test_duplicate_selected_id_and_missing_or_cyclic_ancestry_are_na():
    run = _run()
    run.spans.append(copy.deepcopy(_branch(run)))
    assert _status(run) == "n/a"
    run = _run()
    _branch(run)["parent"] = "unresolved"
    assert _status(run) == "n/a"
    run = _run()
    branch = _branch(run)
    branch["parent"] = branch["id"]
    assert _status(run) == "n/a"


def test_duplicate_root_marker_or_id_is_na():
    run = _run()
    run.spans.append(copy.deepcopy(_root(run)))
    assert _status(run) == "n/a"


def test_duplicate_tool_id_cannot_prove_branch_result():
    run = _run()
    run.spans.append(copy.deepcopy(_tool(run)))
    assert _status(run) == "n/a"


def test_selected_root_or_selected_tool_is_na():
    for kind in ("root", "tool"):
        run = _run()
        target = _root(run) if kind == "root" else _tool(run)
        _root(run)["attrs"][SELECTION] = target["id"]
        assert _status(run) == "n/a"


def test_discarded_branch_cycle_does_not_poison_valid_selected_branch():
    run = _run()
    branch = _branch(run)
    sibling = next(span for span in run.spans if span["parent"] == _root(run)["id"]
                   and span["id"] != branch["id"])
    sibling["parent"] = sibling["id"]
    assert _status(run) == "pass"


def test_identical_event_duplicates_are_not_conflicting():
    run = _run()
    _branch(run)["events"].append(copy.deepcopy(_event(run)))
    assert _status(run) == "pass"


@pytest.mark.parametrize(
    "attrs",
    [
        {CRITERION: "other_criterion", VERDICT: "pass"},
        {CRITERION: "reservation_feasibility", VERDICT: "fail"},
        {CRITERION: "reservation_feasibility", VERDICT: True},
        {CRITERION: "", VERDICT: "pass"},
        {VERDICT: "pass"},
    ],
)
def test_multiple_criteria_conflicting_or_invalid_evaluation_is_na(attrs):
    run = _run()
    _branch(run)["events"].append({"name": EVENT, "attrs": attrs})
    assert _status(run) == "n/a"


def test_root_or_discarded_events_do_not_prove_selected_branch():
    run = _run()
    event = copy.deepcopy(_event(run))
    _branch(run)["events"] = []
    _root(run)["events"].append(event)
    assert _status(run) == "n/a"


def test_only_opt_in_not_in_default_count_or_packs():
    assert "X-024" in EXPERIMENTAL_IDS
    assert "X-024" not in DEFAULT_IDS
    assert "X-024" not in ALL_IDS
    assert "X-024" not in rules.default_rule_ids()
    assert "X-024" not in rules.RULES
    assert "X-024" not in pack_rules()
    assert resolve_alias("selected-branch-supported-by-recorded-evidence") == "X-024"


def test_mixed_runs_do_not_treat_missing_evidence_as_success():
    incomplete = _run("event-na-missing-selected-tool")
    assert _status(_run(), _run()) == "pass"
    assert _status(_run(), incomplete) == "n/a"
    assert _status(incomplete, _run("event-fail")) == "fail"
    assert _status(_run(), _run("event-fail")) == "fail"


def test_recorded_branch_field_must_come_from_root_span():
    run = _run()
    root, branch = _root(run), _branch(run)
    branch["attrs"][SELECTION] = branch["id"]
    del root["attrs"][SELECTION]
    assert _status(run) == "n/a"


def test_root_cannot_be_part_of_a_selected_ancestry_cycle():
    run = _run()
    _root(run)["parent"] = _branch(run)["id"]
    assert _status(run) == "n/a"


def test_malformed_branch_event_attributes_are_na():
    run = _run()
    _event(run)["attrs"] = [CRITERION, VERDICT]
    assert _status(run) == "n/a"
