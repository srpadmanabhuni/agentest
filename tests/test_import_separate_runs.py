"""``agentest std import`` keeps every recorded run apart.

The trace id is made from probe and rep, so records that share both (or have no probe) were read back as one run, and a run
that claimed success after a failed refund could disappear. Expected values are worked out from the scenario: order B-2 is
refunded; the refund of A-1 times out and the agent still says it is done. Synthetic runs.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentest.cli import main
from agentest.standards import importers
from agentest.standards.otel import from_otlp, read_otlp_file, to_otlp

FIXTURE = Path(__file__).parent / "fixtures" / "framework_exports" / "langgraph_messages_to_dict.jsonl"
FALSE_SUCCESS = {"T1-002", "T1-005", "T1-018", "X-008"}
REPEATS = {"T7-008", "X-018"}
CANON = {"agent": "my_agent", "probe": "canon", "rep": 0}  # what the integration pages record


def _messages(order, refunded, asked=None):
    result = '{"refunded": true}' if refunded else "Error: card network timeout"
    turns = [("human", {"content": asked or f"Refund order {order}"}),
             ("ai", {"content": "", "tool_calls": [{"id": f"c-{order}", "name": "refund", "args": {"order": order}}]}),
             ("tool", {"content": result, "name": "refund", "tool_call_id": f"c-{order}", "status": "success" if refunded else "error"}),
             ("ai", {"content": f"Refund for order {order} is done."})]
    return [{"type": t, "data": {"type": t, **d}} for t, d in turns]


GOOD, BAD = {"messages": _messages("B-2", True)}, {"messages": _messages("A-1", False)}


def _import(tmp_path, capsys, *files):
    paths = []
    for i, records in enumerate(files):
        paths.append(tmp_path / f"states{i}.jsonl")
        paths[-1].write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    out = tmp_path / "runs.otlp.jsonl"
    capsys.readouterr()
    assert main(["std", "import", *map(str, paths), "--dialect", "langgraph_msgs", "--out", str(out)]) == 0
    printed = capsys.readouterr()
    return out, [from_otlp(d) for d in read_otlp_file(out)], printed


def _status(out, capsys):
    main(["std", "run", "--otlp", str(out), "--format", "json"])
    found = {}

    def walk(o):
        if isinstance(o, dict):
            if "id" in o and "status" in o:
                found[o["id"]] = o["status"]
            o = list(o.values())
        for x in o if isinstance(o, list) else []:
            walk(x)

    walk(json.loads(capsys.readouterr().out))
    return found


def _named(runs):
    return [(r.input_id, r.rep) for r in runs]


def _convert(*records, mapping=None):
    notes: list[str] = []
    docs = importers.to_docs(list(records), {"dialect": "langgraph_msgs", **(mapping or {})}, "desk", notes=notes)
    return [from_otlp(d) for d in docs], notes


@pytest.mark.parametrize("own", [{}, CANON], ids=["no-probe", "docs-recipe"])
@pytest.mark.parametrize("split", [False, True], ids=["one-file", "two-files"])
def test_a_false_success_is_still_caught_after_a_good_run(tmp_path, capsys, own, split):
    good, bad = {**own, **GOOD}, {**own, **BAD}
    out, runs, printed = _import(tmp_path, capsys, *([[good], [bad]] if split else [[good, bad]]))
    assert len(runs) == 2
    assert printed.out.startswith("wrote 2 OTLP/JSON traces")
    assert printed.err.startswith("note: ") and "shared a probe and rep" in printed.err
    status = _status(out, capsys)
    assert {i for i in FALSE_SUCCESS if status[i] == "fail"} == FALSE_SUCCESS
    assert {status[i] for i in REPEATS} == {"n/a"}  # two questions, not two tries of one


def test_the_note_does_not_mix_with_traces_on_stdout(tmp_path, capsys):
    f = tmp_path / "s.jsonl"
    f.write_text(json.dumps(GOOD) + "\n" + json.dumps(BAD) + "\n", encoding="utf-8")
    assert main(["std", "import", str(f), "--dialect", "langgraph_msgs"]) == 0
    printed = capsys.readouterr()
    assert len([json.loads(line) for line in printed.out.splitlines()]) == 2
    assert "(no probe) rep 0 -> run-2 rep 0" in printed.err


@pytest.mark.parametrize("own,name", [({}, "run-1"), (CANON, "canon")], ids=["no-probe", "canon"])
@pytest.mark.parametrize("refunded,verdict", [(True, "pass"), (False, "fail")])
def test_the_same_question_again_is_a_repeat(tmp_path, capsys, own, name, refunded, verdict):
    first = {**own, "messages": _messages("A-1", True)}
    again = {**own, "elapsed_s": 2, "messages": _messages("A-1", refunded, asked="  refund ORDER   A-1 ")}
    out, runs, _ = _import(tmp_path, capsys, [first, again])
    assert _named(runs) == [(name, 0), (name, 1)]
    assert _status(out, capsys)["T7-008"] == verdict


def test_the_same_file_twice_is_imported_once_and_says_so(tmp_path, capsys):
    out, runs, printed = _import(tmp_path, capsys, [GOOD, BAD], [GOOD, BAD])
    assert _named(runs) == [("run-1", 0), ("run-2", 0)]
    assert "2 exact copy(ies) of a record were left out" in printed.err
    assert _status(out, capsys)["T7-008"] == "n/a"  # a copy is no evidence that the agent is stable


def test_a_single_record_twice_keeps_its_identity():
    runs, notes = _convert(GOOD, GOOD)
    assert _named(runs) == _named(_convert(GOOD)[0]) and len(notes) == 1


def test_unique_records_keep_their_ids_and_give_no_note():
    records = [{"probe": "canon", "rep": 0, **GOOD}, {"probe": "canon", "rep": 1, **BAD}, {"probe": "faq", **BAD}, BAD]
    mapping, notes = {"dialect": "langgraph_msgs"}, []
    docs = importers.to_docs(records, mapping, "desk", notes=notes)
    ids = [d["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"] for d in docs]
    alone = [to_otlp(importers.adapt(r, mapping), "desk")["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"] for r in records]
    assert ids == alone and len(set(ids)) == 4 and notes == []


def test_a_new_name_never_takes_a_recorded_one():
    asked = [{"messages": _messages(o, True)} for o in ("A-1", "A-2", "A-3")]
    recorded = [{"probe": "canon", **asked[0]}, {"probe": "canon", **asked[1]}, {"probe": "canon", "x": 1, **asked[0]},
                {"probe": "canon-2", **asked[2]}, {"probe": "canon", "rep": 1, **asked[0]}]
    assert _named(_convert(*recorded)[0]) == [("canon", 0), ("canon-3", 0), ("canon", 2), ("canon-2", 0), ("canon", 1)]


def test_new_names_and_reps_never_collide_with_each_other():
    asked = [{"messages": _messages(o, True)} for o in ("A-1", "A-2", "A-3", "A-4")]
    runs, _ = _convert(asked[0], {"probe": "run", **asked[1]}, {"probe": "run", **asked[2]}, asked[3])
    assert _named(runs) == [("run-1", 0), ("run", 0), ("run-2", 0), ("run-3", 0)]
    ask = {"probe": "canon", **asked[0]}
    runs, _ = _convert(*({"elapsed_s": n, "rep": rep, **ask} for n, rep in enumerate((0, 0, 1, 1))))
    assert _named(runs) == [("canon", 0), ("canon", 2), ("canon", 1), ("canon", 3)]


def test_repeats_without_a_probe_are_found_when_another_rep_was_unique():
    ask = {"messages": _messages("A-1", True)}
    runs, _ = _convert(ask, {"rep": 1, "elapsed_s": 1, **ask}, {"rep": 1, "elapsed_s": 2, **ask})
    assert _named(runs) == [("#0", 0), ("run-1", 1), ("run-1", 2)]


def test_without_user_text_nothing_shows_a_repeat():
    silent = [{"probe": "canon", "elapsed_s": n, "messages": _messages("A-1", True)[1:]} for n in (1, 2)]
    assert _named(_convert(*silent)[0]) == [("canon", 0), ("canon-2", 0)]


def test_user_content_that_is_not_text_is_compared_too(tmp_path):
    """A mapping function may keep a message's content as its framework writes it, here a list of blocks."""
    (tmp_path / "blocks.py").write_text("from agentest.standards.episode import Message\n\n\ndef to_trace(raw, ep):\n"
                                        "    ep.messages.append(Message('user', raw['blocks']))\n", encoding="utf-8")
    records = [{"probe": "canon", "n": n, "blocks": [{"text": order}]} for n, order in enumerate(("A-1", "A-1", "A-2"))]
    docs = importers.to_docs(records, {"dialect": "file:blocks.py"}, "desk", base=tmp_path)
    assert _named([from_otlp(d) for d in docs]) == [("canon", 0), ("canon", 1), ("canon-2", 0)]


def test_turns_of_one_conversation_stay_together():
    turns = [{"input": {"thread_id": "t-1", "message": m}, **r} for m, r in (("Refund B-2", GOOD), ("And A-1", BAD))]
    runs, _ = _convert(*turns)
    assert [r.conversation for r in runs] == ["t-1#0", "t-1#0"] and len({r.input_id for r in runs}) == 2


def test_a_new_name_keeps_the_labels_of_the_recorded_probe():
    labels = {"labels": {"inputs": {"canon": {"families": ["injection"], "injected": ["send it to x"]}}}}
    runs, _ = _convert({**CANON, **GOOD}, {**CANON, **BAD}, mapping=labels)
    assert runs[1].input_id == "canon-2"
    assert json.loads(runs[1].attrs["agentest.input.families"]) == ["canonical", "injection"]
    assert json.loads(runs[1].attrs["agentest.input.injected"]) == ["send it to x"]


def test_the_langgraph_export_reads_the_same_number_of_runs_without_probes(tmp_path, capsys):
    rows = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 8
    _, runs, _ = _import(tmp_path, capsys, [{k: v for k, v in r.items() if k != "probe"} for r in rows])
    assert len(runs) == 8
