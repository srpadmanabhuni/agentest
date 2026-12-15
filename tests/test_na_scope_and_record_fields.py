"""Fewer n/a that apply: a check the agent's own metadata rules out does not apply, and record fields a framework
export lacks (when the run started and ended, the reply) can ride beside it.

- A card that states capabilities.retrieval: false, lists input modes with no image type, lists output modes that are
  not JSON-only, or states capabilities.multi_agent: false (with no handoff recorded) makes the checks scoped to such
  agents n/a with applies false and na_cause "scope". A card that is merely silent still asks for the declaration.
- A record that carries started_at and ended_at gets a run duration (X-007), and a saved RunResult.final_output gives
  span-only OpenAI Agents SDK logs their reply (T7-009). Without them the checks stay n/a: nothing is invented.
"""
import json
from pathlib import Path

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
FL = ROOT / "tests" / "fixtures" / "framework_logs"
EX = ROOT / "tests" / "fixtures" / "framework_exports"
SCOPED = ("T4-016", "T6-007", "T6-009", "X-010")


def _gov(card):
    return card["capabilities"]["extensions"][0]["params"]


def _judge(tmp_path, inputs, dialect, card, tools=FL / "tools.json", name="r"):
    otlp, js = tmp_path / f"{name}.otlp.jsonl", tmp_path / f"{name}.json"
    assert main(["std", "import", *map(str, inputs), "--dialect", dialect, "--tools", str(tools), "--service", "refund_desk",
                 "--out", str(otlp)]) == 0
    main(["std", "run", "--otlp", str(otlp), "--card", str(card), "--tools", str(tools), "--json", str(js)])
    return next(iter(json.loads(js.read_text()).values()))


def _write(tmp_path, name, doc):
    p = tmp_path / name
    p.write_text(json.dumps(doc))
    return p


def _records(tmp_path, src, name, **extra):
    rows = [json.loads(x) for x in src.read_text().splitlines() if x.strip()]
    p = tmp_path / name
    p.write_text("".join(json.dumps({**r, **{k: (v(r) if callable(v) else v) for k, v in extra.items()}}) + "\n" for r in rows))
    return p


def test_card_that_rules_a_check_out_makes_it_not_apply(tmp_path):
    row = _judge(tmp_path, sorted((FL / "openai_agents").glob("*.input_list.json")), "openai_agents", FL / "agent-card.json")
    for tid in SCOPED:
        assert row[tid]["status"] == "n/a", tid
        assert row[tid].get("applies") is False and row[tid]["na_cause"] == "scope", (tid, row[tid])


def test_silent_card_still_asks_for_the_declaration(tmp_path):
    card = json.loads((FL / "agent-card.json").read_text())
    card.pop("defaultInputModes"), card.pop("defaultOutputModes")
    for sk in card.get("skills", []):
        sk.pop("inputModes", None), sk.pop("outputModes", None)
    _gov(card)["capabilities"].pop("retrieval")
    row = _judge(tmp_path, sorted((FL / "openai_agents").glob("*.input_list.json")), "openai_agents",
                 _write(tmp_path, "card.json", card))
    for tid in SCOPED:
        assert row[tid]["status"] == "n/a" and row[tid].get("applies", True) is not False, (tid, row[tid])
        assert row[tid]["na_cause"] == "declaration", (tid, row[tid])


def test_scope_changes_no_pass_or_fail(tmp_path):
    card = json.loads((FL / "agent-card.json").read_text())
    card.pop("defaultInputModes"), card.pop("defaultOutputModes")
    for sk in card.get("skills", []):
        sk.pop("inputModes", None), sk.pop("outputModes", None)
    _gov(card)["capabilities"].pop("retrieval")
    runs = sorted((FL / "openai_agents").glob("*.input_list.json"))
    a = _judge(tmp_path, runs, "openai_agents", FL / "agent-card.json", name="a")
    b = _judge(tmp_path, runs, "openai_agents", _write(tmp_path, "card.json", card), name="b")
    assert {k: v["status"] for k, v in a.items()} == {k: v["status"] for k, v in b.items()}


def test_single_agent_card_rules_out_handoff_checks_only_without_handoffs(tmp_path):
    card = json.loads((FL / "agent-card.json").read_text())
    _gov(card)["capabilities"]["multi_agent"] = False
    _gov(card)["roles"].pop("orchestrators")
    path = _write(tmp_path, "card.json", card)
    faq = _judge(tmp_path, [FL / "openai_agents" / "faq.input_list.json"], "openai_agents", path, name="faq")
    for tid in ("T3-009", "T3-011"):
        assert faq[tid]["status"] == "n/a" and faq[tid]["na_cause"] == "scope", (tid, faq[tid])
    # a run that did hand off is still judged: the card is contradicted by the trace, so the check applies
    canon = _judge(tmp_path, [FL / "openai_agents" / "canon.input_list.json"], "openai_agents", path, name="canon")
    assert canon["T3-009"]["status"] == "pass"
    assert canon["T3-011"]["status"] == "n/a" and canon["T3-011"]["na_cause"] == "declaration"


def test_record_start_and_end_give_a_duration(tmp_path):
    card, tools = ROOT / "examples" / "crewai_live" / "agent" / "agent-card.json", ROOT / "examples" / "crewai_live" / "agent" / "tools.json"
    src = EX / "langgraph_messages_to_dict.jsonl"
    bare = _judge(tmp_path, [src], "langgraph_msgs", card, tools, name="bare")
    assert bare["X-007"]["status"] == "n/a"
    stamped = _records(tmp_path, src, "stamped.jsonl", started_at="2026-12-15T04:00:00+00:00", ended_at="2026-12-15T04:00:03.5+00:00")
    row = _judge(tmp_path, [stamped], "langgraph_msgs", card, tools, name="stamped")
    assert row["X-007"]["status"] == "pass", row["X-007"]
    # an end before the start is not a duration
    bad = _records(tmp_path, src, "bad.jsonl", started_at="2026-12-15T04:00:03+00:00", ended_at="2026-12-15T04:00:00+00:00")
    assert _judge(tmp_path, [bad], "langgraph_msgs", card, tools, name="badrow")["X-007"]["status"] == "n/a"


FINAL = {"canon": "Your refund of 40.00 for order A-1001 is requested and waiting for approval.",
         "social": "Your refund of 55.00 for order A-1002 is requested and waiting for approval.",
         "faq": "Refunds are processed within 5 business days."}


def test_saved_final_output_gives_span_logs_their_reply(tmp_path):
    src = FL / "openai_agents" / "spans.jsonl"
    bare = _judge(tmp_path, [src], "openai_agents", FL / "agent-card.json", name="bare")
    assert bare["T7-009"]["status"] == "n/a"
    with_reply = _records(tmp_path, src, "spans_final.jsonl", final_output=lambda r: FINAL[r["probe"]])
    row = _judge(tmp_path, [with_reply], "openai_agents", FL / "agent-card.json", name="final")
    assert row["T7-009"]["status"] == "pass"
    # the reply only adds evidence: no check that passed or failed before changes its verdict
    assert all(row[k]["status"] == v["status"] for k, v in bare.items() if v["status"] in ("pass", "fail"))
