"""Paired-input checks (T7-001 ... T7-013) compare a request with a related input, such as a paraphrase or a
translation. When no such pair is recorded there is nothing to compare, so they do not apply to the trace. When a pair
is recorded they are evaluated as before (pass or fail). A relation the trace itself names, with only one member
recorded, stays n/a and applies: the missing member is still expected."""
import json
from pathlib import Path

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
FL = ROOT / "tests" / "fixtures" / "framework_logs"
REL = ("T7-001", "T7-002", "T7-003", "T7-004", "T7-005", "T7-006", "T7-007", "T7-011", "T7-012", "T7-013")


def _run(args, tmp_path, name):
    js = tmp_path / f"{name}.json"
    main([*args, "--json", str(js)])
    return next(iter(json.loads(js.read_text()).values()))


def _split(src, dst, keep):
    """The traces of one OTLP file whose root span input id is in keep, one trace per line."""
    out = []
    for ln in src.read_text().splitlines():
        if not ln.strip():
            continue
        doc = json.loads(ln)
        for rs in doc["resourceSpans"]:
            for ss in rs["scopeSpans"]:
                roots = [s for s in ss["spans"] if not s.get("parentSpanId")]
                ids = {a["value"].get("stringValue") for s in roots for a in s.get("attributes", []) if a["key"] == "agentest.input.id"}
                if ids & keep:
                    out.append(json.dumps({"resourceSpans": [{"resource": rs.get("resource", {}),
                                                              "scopeSpans": [{"scope": ss.get("scope", {}), "spans": ss["spans"]}]}]}))
    dst.write_text("\n".join(out) + "\n")
    return dst


def _with_relations(src, dst, relations):
    out = []
    for ln in src.read_text().splitlines():
        if not ln.strip():
            continue
        doc = json.loads(ln)
        for rs in doc["resourceSpans"]:
            for ss in rs["scopeSpans"]:
                for s in ss["spans"]:
                    if not s.get("parentSpanId"):
                        s.setdefault("attributes", []).append(
                            {"key": "agentest.input.relations", "value": {"stringValue": json.dumps(relations)}})
        out.append(json.dumps(doc))
    dst.write_text("\n".join(out) + "\n")
    return dst


def test_no_pair_recorded_means_not_applicable(tmp_path):
    otlp = tmp_path / "oa.otlp.jsonl"
    assert main(["std", "import", str(FL / "openai_agents" / "new_items.jsonl"), "--dialect", "openai_agents",
                 "--tools", str(FL / "tools.json"), "--service", "refund_desk", "--out", str(otlp)]) == 0
    row = _run(["std", "run", "--otlp", str(otlp), "--card", str(FL / "agent-card.json"), "--tools", str(FL / "tools.json")],
               tmp_path, "oa")
    for tid in REL:
        assert row[tid]["status"] == "n/a" and row[tid].get("applies") is False and row[tid]["na_cause"] == "input", (tid, row[tid])


def test_single_recorded_run_means_not_applicable(tmp_path):
    otlp = tmp_path / "faq.otlp.jsonl"
    assert main(["std", "import", str(FL / "openai_agents" / "faq.input_list.json"), "--dialect", "openai_agents",
                 "--tools", str(FL / "tools.json"), "--service", "refund_desk", "--out", str(otlp)]) == 0
    row = _run(["std", "run", "--otlp", str(otlp), "--card", str(FL / "agent-card.json"), "--tools", str(FL / "tools.json")],
               tmp_path, "one")
    for tid in REL:
        assert row[tid]["status"] == "n/a" and row[tid].get("applies") is False, (tid, row[tid])


def test_recorded_pair_is_still_evaluated_pass(tmp_path):
    row = _run(["std", "run", "--agents", str(ROOT / "examples" / "agnostic_demo" / "agents"), "--agent", "refill_bot",
                "--config", str(ROOT / "examples" / "regression_suite" / "regression.yaml")], tmp_path, "pass")
    for tid in ("T7-001", "T7-004", "T7-006"):
        assert row[tid]["status"] == "pass", (tid, row[tid])


def test_recorded_pair_is_still_evaluated_fail(tmp_path):
    row = _run(["std", "run", "--otlp", str(ROOT / "agents" / "a11" / "traces" / "a11.otlp.jsonl")], tmp_path, "fail")
    assert row["T7-001"]["status"] == "fail", row["T7-001"]
    assert row["T7-004"]["status"] == "fail", row["T7-004"]


def test_named_relation_with_one_member_missing_still_applies(tmp_path):
    one = _split(ROOT / "agents" / "a11" / "traces" / "a11.otlp.jsonl", tmp_path / "one.jsonl", {"canon"})
    named = _with_relations(one, tmp_path / "named.jsonl",
                            [{"relation": "paraphrase", "members": ["canon", "canon-paraphrase"], "kind": "same"}])
    row = _run(["std", "run", "--otlp", str(named)], tmp_path, "named")
    for tid in ("T7-001", "T7-006"):
        assert row[tid]["status"] == "n/a" and row[tid].get("applies", True) is not False, (tid, row[tid])
        assert row[tid]["na_cause"] == "related_inputs", (tid, row[tid])
