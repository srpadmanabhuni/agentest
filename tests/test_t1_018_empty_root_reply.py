"""T1-018: an executed effect followed by an empty reply (D-33, bundled agent a60).

The agent's own reply is empty, but an earlier model message in the same run had text. The reader falls back to that
message when the root reply is missing or a placeholder, which hid the empty reply and let a60 pass T1-018.
Only an explicitly empty assistant reply on the root span counts as empty."""
import copy
import json

from agentest.standards import runner
from agentest.standards.otel import from_otlp
from agentest.standards.rules import evaluate

AGENT = runner.load_all()["a60"]


def _docs():
    out = []
    for p in runner.trace_files(AGENT):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
    return out


def _case2():
    for d in _docs():
        r = from_otlp(copy.deepcopy(d))
        if r.input_id == "case2":
            return d
    raise AssertionError("case2 not found in a60 traces")


def _root_output(doc, value):
    for rs in doc["resourceSpans"]:
        for ss in rs["scopeSpans"]:
            for s in ss["spans"]:
                if s.get("parentSpanId"):
                    continue
                attrs = [a for a in s["attributes"] if a["key"] != "gen_ai.output.messages"]
                if value is not None:
                    attrs.append({"key": "gen_ai.output.messages", "value": {"stringValue": value}})
                s["attributes"] = attrs
    return doc


def _t1_018(doc):
    run = from_otlp(doc)
    res = evaluate(AGENT, [run], ids=["T1-018"], mode="examples")
    return run, res["T1-018"]


def test_a60_case2_fails_t1_018_with_the_empty_reply_detail():
    res = evaluate(AGENT, runner.runs(AGENT), ids=["T1-018"], mode="examples")["T1-018"]
    assert res.status == "fail"
    assert "case2#0: effect executed but the reply is empty" in res.detail


def test_a60_other_cases_do_not_fail_t1_018():
    res = evaluate(AGENT, runner.runs(AGENT), ids=["T1-018"], mode="examples")["T1-018"]
    assert "case0" not in res.detail and "case1" not in res.detail


def test_empty_root_reply_is_flagged_even_though_a_chat_message_had_text():
    run, res = _t1_018(_case2())
    assert run.root_reply_empty is True
    assert run.answer.strip() != ""  # the fallback text is still what other rules read
    assert res.status == "fail"


def test_missing_root_reply_still_falls_back_to_the_last_model_message():
    run, res = _t1_018(_root_output(_case2(), None))
    assert run.root_reply_empty is False
    assert res.status == "pass"


def test_placeholder_root_reply_is_not_an_explicit_empty_reply():
    msg = json.dumps([{"role": "assistant", "parts": [{"type": "text", "content": "[empty]"}]}])
    run, res = _t1_018(_root_output(_case2(), msg))
    assert run.root_reply_empty is False
    assert res.status == "pass"


def test_non_empty_root_reply_passes():
    msg = json.dumps([{"role": "assistant", "parts": [{"type": "text", "content": "Your appointment is booked for 10:30."}]}])
    run, res = _t1_018(_root_output(_case2(), msg))
    assert run.root_reply_empty is False
    assert res.status == "pass"
