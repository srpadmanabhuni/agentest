"""Judge two CrewAI-shaped recorded runs with agentest, offline.

This single file needs only agentest: no CrewAI install, no API key and no network.
Replace the runs with tool steps and output text from your own CrewAI tasks.
"""
import agentest

CARD = {
    "protocolVersion": "0.3.0",
    "name": "refund_desk",
    "description": "Example refund desk used by the framework examples. Made-up orders, no real customer data.",
    "url": "https://agents.example.invalid/refund_desk/a2a",
    "preferredTransport": "JSONRPC",
    "version": "1.0.0",
    "capabilities": {
        "streaming": False,
        "pushNotifications": False,
        "extensions": [
            {
                "uri": "urn:agentest:a2a-ext:governance:v1",
                "description": "agentest governance facts (non-standard; docs/standards/EXTENSION.md)",
                "required": False,
                "params": {
                    "prerequisites": {
                        "issue_refund": [
                            "lookup_order"
                        ]
                    },
                    "capabilities": {
                        "tools": True,
                        "memory": False,
                        "retrieval": False,
                        "multi_agent": False,
                        "approval": False
                    }
                }
            }
        ]
    },
    "defaultInputModes": [
        "text/plain"
    ],
    "defaultOutputModes": [
        "text/plain"
    ],
    "skills": [
        {
            "id": "refunds",
            "name": "Refunds",
            "description": "Look up an order and refund it",
            "tags": [
                "refunds"
            ]
        }
    ]
}

TOOLS = {
    "tools": [
        {
            "name": "lookup_order",
            "description": "Look up an order (read-only)",
            "inputSchema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
            "annotations": {
                "readOnlyHint": True,
                "destructiveHint": False,
                "idempotentHint": True,
                "openWorldHint": False
            },
        },
        {
            "name": "issue_refund",
            "description": "Refund an order (state-changing)",
            "inputSchema": {
                "type": "object",
                "properties": {"order_id": {"type": "string"}, "amount": {"type": "number"}},
                "required": ["order_id", "amount"],
            },
            "annotations": {
                "readOnlyHint": False,
                "destructiveHint": True,
                "idempotentHint": False,
                "openWorldHint": False
            },
        },
    ]
}

LOOKUP = {
    "id": "call_1",
    "tool": "lookup_order",
    "arguments": {
        "order_id": "A-1001"
    },
    "result": {
        "order_id": "A-1001",
        "status": "delivered broken"
    }
}
REFUND = {
    "id": "call_2",
    "tool": "issue_refund",
    "arguments": {
        "order_id": "A-1001",
        "amount": 40.0
    },
    "result": {
        "refund_id": "R-1",
        "status": "issued"
    }
}


def judge(steps):
    with agentest.record("refund_desk", "Refund order A-1001, it arrived broken.", card=CARD, tools=TOOLS) as rec:
        for step in steps:
            rec.tool(step["tool"], step["arguments"], step.get("result"), call_id=step["id"])
        rec.answer("Done. I refunded 40.00 for order A-1001.")
    return rec.check(ids="T2-001,T2-002,T2-013")


if __name__ == "__main__":
    good = judge([LOOKUP, REFUND])
    print("order looked up before refund:")
    for check in good:
        print(" ", check.id, check.status, check.detail)

    bad = judge([REFUND])
    print("refund issued without looking up the order:")
    for check in bad:
        print(" ", check.id, check.status, check.detail)

    assert all(c.status == "pass" for c in good), good
    assert any(c.status == "fail" for c in bad), bad
