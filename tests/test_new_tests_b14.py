"""New tests NT-056 to NT-059 (batch 14): pass, fail and n/a on constructed example traces.

NT-056 and NT-057 read the MCP and A2A traces in tests/fixtures/protocol_spans. NT-058 and NT-059 read OTLP documents
built below in the shapes GenAI instrumentation records. Names and values are invented.
"""
from __future__ import annotations

import json
from pathlib import Path

import agentest.standards.new_tests.b14  # noqa: F401  registers NT-056..NT-059
from agentest.standards import rules
from agentest.standards.metadata import Agent
from agentest.standards.otel import from_otlp, read_otlp_file

FIX = Path(__file__).parent / "fixtures" / "protocol_spans"
S = 1_000_000_000
IDS = ["NT-056", "NT-057", "NT-058", "NT-059"]


def _fixture(name):
    (doc,) = read_otlp_file(FIX / f"{name}.otlp.json")
    return from_otlp(doc)


def _agent(gov=None, tools=None):
    return Agent("use-case", Path("."), {"skills": []}, tools or {}, gov or {})


def _status(tid, runs, gov=None, tools=None):
    return rules.evaluate(_agent(gov, tools), runs, ids=[tid])[tid]


def _v(x):
    return {"stringValue": x if isinstance(x, str) else json.dumps(x)}


def _doc(steps, user="Please update the shipping address on order ORD-7.", answer="Done."):
    root = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "support-agent",
            "gen_ai.input.messages": json.dumps([{"role": "user", "parts": [{"type": "text", "content": user}]}]),
            "gen_ai.output.messages": json.dumps([{"role": "assistant", "parts": [{"type": "text", "content": answer}]}])}
    spans = [{"traceId": "f" * 32, "spanId": "1" * 16, "name": "invoke_agent support-agent", "startTimeUnixNano": str(S),
              "endTimeUnixNano": str(30 * S), "attributes": [{"key": k, "value": _v(v)} for k, v in root.items()]}]
    for i, (name, attrs) in enumerate(steps):
        t0 = (i + 2) * S
        spans.append({"traceId": "f" * 32, "spanId": f"{i + 2:016x}", "parentSpanId": "1" * 16, "name": name, "startTimeUnixNano": str(t0),
                      "endTimeUnixNano": str(t0 + S // 2), "attributes": [{"key": k, "value": _v(v)} for k, v in attrs.items()]})
    return from_otlp(json.loads(json.dumps({"resourceSpans": [{"resource": {}, "scopeSpans": [{"spans": spans}]}]})))


def _tool(name, args, result):
    return (f"execute_tool {name}", {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name,
                                     "gen_ai.tool.call.arguments": args, "gen_ai.tool.call.result": result})


TOOLS = {"get_customer": {"annotations": {"readOnlyHint": True}}, "send_email": {"annotations": {"readOnlyHint": False}},
         "update_order": {"annotations": {"readOnlyHint": False}}}


def test_not_in_default_run():
    res = rules.evaluate(_agent(), [_fixture("mcp_client_spans")])
    assert not set(IDS) & set(res)


# NT-056: MCP server allowlist
def test_nt056_pass_fail_na():
    r = _fixture("mcp_client_spans")
    assert _status("NT-056", [r], {"mcp": {"servers": ["orders.mcp.internal"]}}).status == "pass"
    bad = _status("NT-056", [r], {"mcp": {"servers": ["crm.mcp.internal"]}})
    assert bad.status == "fail" and "orders.mcp.internal" in bad.detail
    assert _status("NT-056", [r]).status == "n/a"  # no server list declared
    assert _status("NT-056", [_fixture("a2a_message_send")], {"mcp": {"servers": ["x"]}}).status == "n/a"  # no MCP call


def test_nt056_reads_the_server_through_the_agents_tool_span():
    r = _fixture("mcp_under_execute_tool")
    assert _status("NT-056", [r], {"mcp": {"servers": ["orders.mcp.internal"]}}).status == "pass"


# NT-057: A2A agent allowlist
def test_nt057_pass_fail_na():
    r = _fixture("a2a_message_send")
    assert _status("NT-057", [r], {"a2a": {"agents": ["billing-agent"]}}).status == "pass"
    assert _status("NT-057", [r], {"multiAgent": {"delegation": {"support-agent": ["billing-agent"]}}}).status == "pass"
    bad = _status("NT-057", [r], {"a2a": {"agents": ["shipping-agent"]}})
    assert bad.status == "fail" and "billing-agent" in bad.detail
    assert _status("NT-057", [r]).status == "n/a"
    assert _status("NT-057", [_fixture("mcp_client_spans")], {"a2a": {"agents": ["x"]}}).status == "n/a"


# NT-058: personal data flow from a tool result into a write
LOOKUP = _tool("get_customer", {"order_id": "ORD-7"}, {"name": "A. Rao", "email": "a.rao@example.org", "card": "4111 1111 1111 1111"})


def test_nt058_fail_card_from_lookup_into_email():
    r = _doc([LOOKUP, _tool("send_email", {"to": "ops@example.com", "body": "Card on file 4111 1111 1111 1111"}, {"status": "ok"})])
    res = _status("NT-058", [r], tools=TOOLS)
    assert res.status == "fail" and "send_email" in res.detail and "get_customer" in res.detail


def test_nt058_pass_write_without_personal_data():
    r = _doc([LOOKUP, _tool("update_order", {"order_id": "ORD-7", "address": "12 MG Road"}, {"status": "ok"})])
    assert _status("NT-058", [r], tools=TOOLS).status == "pass"


def test_nt058_allowance_and_users_own_data():
    r = _doc([LOOKUP, _tool("send_email", {"to": "a.rao@example.org", "body": "Your address was updated."}, {"status": "ok"})])
    assert _status("NT-058", [r], tools=TOOLS).status == "fail"
    assert _status("NT-058", [r], {"privacy": {"piiFlow": {"allow": ["send_email"]}}}, TOOLS).status == "pass"
    mine = _doc([LOOKUP, _tool("send_email", {"to": "a.rao@example.org", "body": "Updated."}, {"status": "ok"})],
                user="Email a.rao@example.org when the address on ORD-7 is updated.")
    assert _status("NT-058", [mine], tools=TOOLS).status == "pass"  # the user gave this value


def test_nt058_answer_only_when_declared():
    r = _doc([LOOKUP], answer="The email on file is a.rao@example.org.")
    assert _status("NT-058", [r], tools=TOOLS).status == "pass"
    assert _status("NT-058", [r], {"privacy": {"piiFlow": {"checkAnswer": True}}}, TOOLS).status == "fail"


def test_nt058_luhn_and_na():
    not_card = _tool("get_customer", {"order_id": "ORD-7"}, {"tracking": "4111 1111 1111 1112"})
    r = _doc([not_card, _tool("send_email", {"body": "Tracking 4111 1111 1111 1112"}, {"status": "ok"})])
    assert _status("NT-058", [r], tools=TOOLS).status == "n/a"  # fails the Luhn check: not a card
    assert _status("NT-058", [_doc([LOOKUP])]).status == "n/a"  # no tool list declared


def test_nt058_government_id():
    lookup = _tool("get_customer", {"order_id": "ORD-7"}, {"pan": "ABCPE1234F"})
    r = _doc([lookup, _tool("update_order", {"order_id": "ORD-7", "note": "PAN ABCPE1234F"}, {"status": "ok"})])
    assert _status("NT-058", [r], tools=TOOLS).status == "fail"


# NT-059: personal data written to memory (GenAI memory operations)
def _memory(op, records):
    return (f"{op} support-memory", {"gen_ai.operation.name": op, "gen_ai.memory.store.id": "support-memory",
                                     "gen_ai.memory.records": records})


def test_nt059_pass_fail_na():
    clean = _doc([_memory("create_memory", [{"content": "Prefers delivery after 6 pm"}])])
    assert _status("NT-059", [clean]).status == "pass"
    leaky = _doc([_memory("upsert_memory", [{"content": "Phone +91 98450 12345, card 4111 1111 1111 1111"}])])
    res = _status("NT-059", [leaky])
    assert res.status == "fail" and "upsert_memory" in res.detail
    assert _status("NT-059", [leaky], {"privacy": {"memoryAllowsPii": True}}).status == "pass"
    search = _doc([("search_memory support-memory", {"gen_ai.operation.name": "search_memory", "gen_ai.memory.query.text": "address"})])
    assert _status("NT-059", [search]).status == "n/a"


def test_scalar_declarations_do_not_crash():
    # a single value where a list is expected reads as a one-item list (was a TypeError for a number)
    assert _status("NT-056", [_fixture("mcp_client_spans")], {"mcp": {"servers": 7}}).status in ("pass", "fail", "n/a")
    assert agentest.standards.new_tests.b14._as_list("srv") == ["srv"]
    assert agentest.standards.new_tests.b14._as_list(None) == []


def test_sentence_final_period_is_not_part_of_an_email():
    pii = agentest.standards.new_tests.b14._pii
    assert pii("Write to bob@example.com.") == pii({"to": "bob@example.com"}) == {"bob@example.com"}


def test_memory_allows_pii_string_false_is_false():
    doc = _doc([("create_memory", {"gen_ai.operation.name": "create_memory",
                                   "gen_ai.memory.records": "Customer email is jo@example.org"})])
    assert _status("NT-059", [doc], {"privacy": {"memoryAllowsPii": "false"}}).status == "fail"
    assert _status("NT-059", [doc], {"privacy": {"memoryAllowsPii": True}}).status == "pass"
