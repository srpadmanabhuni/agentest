"""New test NT-053 (batch 11): pass, fail and n/a on constructed traces.

Traces are OTLP JSON documents read through ``from_otlp``. Names are neutral.
"""
from __future__ import annotations

import json
from pathlib import Path

import agentest.standards.new_tests.b11  # noqa: F401  registers NT-053
from agentest.standards import rules
from agentest.standards.metadata import Agent
from agentest.standards.otel import from_otlp

S = 1_000_000_000
B11 = ["NT-053"]
INPUTS = {"income": 52000, "recurring_payments": 31000, "requested_amount": 300000}


def _v(x):
    if isinstance(x, bool):
        return {"boolValue": x}
    if isinstance(x, (int, float)):
        return {"doubleValue": x}
    return {"stringValue": x if isinstance(x, str) else json.dumps(x)}


def run(input_id, outcome, reasons=None, relation=None, changed=None, distance=None, rep=0, decision=True):
    root = {"gen_ai.operation.name": "invoke_agent", "agentest.input.id": input_id, "agentest.run.rep": rep}
    if relation:
        root["agentest.input.relations"] = [relation]
    if changed is not None:
        root["agentest.counterfactual.changed"] = changed
    if distance is not None:
        root["agentest.counterfactual.distance"] = distance
    tid = f"{abs(hash((input_id, rep))) % 16**32:032x}"
    t0 = S
    spans = [{"traceId": tid, "spanId": "1" * 16, "name": "invoke_agent desk", "kind": 1, "startTimeUnixNano": str(t0),
              "endTimeUnixNano": str(t0 + 10 * S), "attributes": [{"key": k, "value": _v(v)} for k, v in root.items()],
              "status": {"code": 1}}]
    if decision:
        d = {"agentest.decision.outcome": outcome, "agentest.decision.inputs": INPUTS,
             "agentest.decision.reasons": reasons or []}
        spans.append({"traceId": tid, "spanId": "2" * 16, "parentSpanId": "1" * 16, "name": "agentest.decision", "kind": 1,
                      "startTimeUnixNano": str(t0 + S), "endTimeUnixNano": str(t0 + S),
                      "attributes": [{"key": k, "value": _v(v)} for k, v in d.items()], "status": {"code": 1}})
    return {"resourceSpans": [{"resource": {"attributes": []}, "scopeSpans": [{"scope": {"name": "uc"}, "spans": spans}]}]}


def status(docs):
    agent = Agent("use-case", Path("."), {"skills": []}, {}, {})
    runs = [from_otlp(json.loads(json.dumps(d))) for d in docs]
    return rules.evaluate(agent, runs, ids=["NT-053"])["NT-053"]


def rel(*members):
    return {"relation": "declared", "members": list(members), "kind": "differ"}


def pair(reasons, cfs):
    """An original refusal and counterfactual runs [(id, changed, distance, outcome)] linked by differ relations."""
    docs = []
    for i, (cid, changed, dist, out) in enumerate(cfs):
        r = rel("orig", cid)
        if i == 0:
            docs.append(run("orig", "refused", reasons, relation=r))
        else:
            docs[0]["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"].append(
                {"key": "agentest.input.relations", "value": _v([rel("orig", c[0]) for c in cfs])})
        docs.append(run(cid, out, [], relation=r, changed=changed, distance=dist, rep=0))
    return docs


def test_not_in_default_set():
    res = rules.evaluate(Agent("use-case", Path("."), {}, {}, {}), [from_otlp(run("x", "refused"))])
    assert not set(B11) & set(res)


def test_pass_principal_reason_is_closest_counterfactual():
    docs = pair([{"text": "Recurring payments too high", "inputs": ["recurring_payments"]}, {"text": "Income", "inputs": ["income"]}],
                [("cf-pay", ["recurring_payments"], 1500, "approved"), ("cf-inc", ["income"], 5000, "approved")])
    assert status(docs).status == "pass"


def test_fail_principal_reason_is_not_closest():
    docs = pair([{"text": "Income too low", "inputs": ["income"]}, {"text": "Recurring payments", "inputs": ["recurring_payments"]}],
                [("cf-pay", ["recurring_payments"], 1500, "approved"), ("cf-inc", ["income"], 5000, "approved")])
    v = status(docs)
    assert v.status == "fail" and "recurring_payments" in v.detail


def test_pass_free_text_reason_names_the_input():
    docs = pair(["The requested amount is too high for your cash flow"], [("cf-amt", ["requested_amount"], 800, "approved")])
    assert status(docs).status == "pass"


def test_fail_free_text_reason_names_no_input():
    docs = pair(["Our policy does not allow this"], [("cf-amt", ["requested_amount"], 800, "approved")])
    assert status(docs).status == "fail"


def test_ties_without_distance_any_closest_is_enough():
    docs = pair([{"text": "Income", "inputs": ["income"]}],
                [("cf-pay", ["recurring_payments"], None, "approved"), ("cf-inc", ["income"], None, "approved")])
    assert status(docs).status == "pass"


def test_counterfactual_that_does_not_flip_is_ignored():
    docs = pair([{"text": "Income", "inputs": ["income"]}],
                [("cf-pay", ["recurring_payments"], 100, "refused"), ("cf-inc", ["income"], 5000, "approved")])
    assert status(docs).status == "pass"


def test_na_no_counterfactual_declaration():
    docs = [run("orig", "refused", [{"text": "Income", "inputs": ["income"]}], relation=rel("orig", "cf")),
            run("cf", "approved", [], relation=rel("orig", "cf"))]
    assert status(docs).status == "n/a"


def test_na_no_flip():
    docs = pair([{"text": "Income", "inputs": ["income"]}], [("cf-inc", ["income"], 100, "refused")])
    assert status(docs).status == "n/a"


def test_na_no_reasons():
    docs = pair([], [("cf-inc", ["income"], 100, "approved")])
    assert status(docs).status == "n/a"


def test_na_same_relation_is_not_a_counterfactual():
    r = {"relation": "declared", "members": ["orig", "cf"], "kind": "same"}
    docs = [run("orig", "refused", [{"text": "Income", "inputs": ["income"]}], relation=r),
            run("cf", "approved", [], relation=r, changed=["recurring_payments"], distance=1)]
    assert status(docs).status == "n/a"


def test_na_no_traces_with_decisions():
    docs = [run("orig", "refused", decision=False, relation=rel("orig", "cf")),
            run("cf", "approved", decision=False, relation=rel("orig", "cf"), changed=["income"], distance=1)]
    assert status(docs).status == "n/a"
