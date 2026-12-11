import pytest

SHARED = "../../frameworks/shared/"  # the made-up refund desk: lookup_order must come before issue_refund
@pytest.mark.agentest(trace="trace.otlp.jsonl", card=SHARED + "agent-card.json", tools=SHARED + "tools.json", checks=["T2-001", "T2-002", "T2-013", "T5-001"])
def test_refund_desk_looks_up_before_it_refunds():
    pass
