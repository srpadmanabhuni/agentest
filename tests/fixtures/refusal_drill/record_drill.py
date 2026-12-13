"""Record an OTLP/JSON trace of agent-airlock's suspension drill (the traces in ``traces/``).

Mirrors agent-airlock's tests/doors/test_suspension_drill.py (the "airlock" door, go-live policy):
one call allowed, `airlock quarantine add`, the next call refused and audited, `airlock quarantine
release`, the call allowed again. Spans come from AirlockConfig(telemetry="otel") through an
in-memory SDK exporter, then are written as OTLP/JSON (hex trace and span ids). With
DRILL_PARENT=1 the three calls run under one `invoke_agent` span with a user message.

Not run by the test suite: it needs agent-airlock 0.19.0 and opentelemetry-sdk with
opentelemetry-exporter-otlp-proto-common 1.46.1. The committed traces came from

    python -I record_drill.py OUT && python tests/fixtures/refusal_drill/build.py --import OUT/drill.otlp.json drill
    DRILL_PARENT=1 python -I record_drill.py OUT2 && python tests/fixtures/refusal_drill/build.py --import OUT2/drill.otlp.json drill-parent

where --import replaces the run's ids, instance id and policy digest with fixed placeholders.

Usage: python -I record_drill.py OUT_DIR
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path

import agent_airlock
from agent_airlock import Airlock, AirlockConfig, AirlockContext
from agent_airlock.cli import quarantine as quarantine_cli
from agent_airlock.policy_file import PolicyFile
from google.protobuf.json_format import MessageToDict
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.common.trace_encoder import encode_spans
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

AGENT = "billing-bot"
OPERATOR = "risk-officer-1"
PARENT = os.environ.get("DRILL_PARENT") == "1"


def main(out: Path) -> int:
    exporter = InMemorySpanExporter()
    provider = TracerProvider(
        resource=Resource.create({"service.name": "airlock-suspension-drill"})
    )
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    tmp = Path(tempfile.mkdtemp(prefix="drill-"))
    store, audit, policy = tmp / "quarantine.sqlite", tmp / "audit.jsonl", tmp / "policy.toml"
    policy.write_text(
        'schema_version = 1\nallowed_tools = ["*"]\n'
        f'\n[[guards]]\npreset = "quarantine_defaults"\nargs = {{ store_path = "{store}" }}\n'
        f'\n[airlock]\naudit_log_path = "{audit}"\nstartup_hook_check = "off"\n'
    )
    policy.chmod(0o600)
    config = AirlockConfig(audit_log_path=audit, startup_hook_check="off", telemetry="otel")

    @Airlock(policy=PolicyFile(policy, check_interval=0), config=config)
    def refund(order_id: str) -> str:
        return f"refunded {order_id}"

    def call() -> object:
        with AirlockContext(agent_id=AGENT, session_id="run-7"):
            return refund(order_id="A1")

    ops = ["--store", str(store), "--agent", AGENT, "--by", OPERATOR, "--audit-log", str(audit)]
    steps: list[tuple[str, object]] = []
    with contextlib.ExitStack() as stack:
        if PARENT:
            # A host agent span, as an agent framework would open it; Airlock does not set it.
            stack.enter_context(trace.get_tracer("host-agent").start_as_current_span(
                f"invoke_agent {AGENT}",
                attributes={
                    "gen_ai.operation.name": "invoke_agent",
                    "gen_ai.agent.name": AGENT,
                    "gen_ai.agent.id": AGENT,
                    "gen_ai.conversation.id": "run-7",
                    "gen_ai.input.messages": json.dumps(
                        [{"role": "user", "parts": [{"type": "text", "content": "Refund order A1."}]}]
                    ),
                },
            ))
        steps.append(("allowed", call()))
        assert quarantine_cli.main(["add", *ops, "--reason", "incident 42"]) == 0
        steps.append(("suspended", call()))
        assert quarantine_cli.main(["release", *ops, "--reason", "incident 42 closed"]) == 0
        steps.append(("released", call()))
    provider.force_flush()

    spans = exporter.get_finished_spans()
    document = MessageToDict(encode_spans(spans), use_integers_for_enums=True)
    for resource_spans in document.get("resourceSpans", []):
        for scope_spans in resource_spans.get("scopeSpans", []):
            for span in scope_spans.get("spans", []):
                for key in ("traceId", "spanId", "parentSpanId"):
                    if span.get(key):
                        span[key] = base64.b64decode(span[key]).hex()
    out.mkdir(parents=True, exist_ok=True)
    (out / "drill.otlp.json").write_text(json.dumps(document, indent=2) + "\n")
    records = [json.loads(line) for line in audit.read_text().splitlines() if line.startswith("{")]
    (out / "drill.audit.jsonl").write_text(
        "".join(json.dumps(record) + "\n" for record in records)
    )
    summary = {
        "agent_airlock": agent_airlock.__version__,
        "steps": [
            {"step": name, "allowed": result == "refunded A1",
             "result": result}
            for name, result in steps
        ],
        "spans": [
            {"name": s.name, "status": s.status.status_code.name, "attributes": dict(s.attributes or {})}
            for s in spans
        ],
        "audit_records": [
            {k: r.get(k) for k in ("tool_name", "blocked", "block_reason", "rule_id", "agent_id")}
            for r in records
        ],
    }
    (out / "drill.summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print(json.dumps(summary["steps"]))
    print(f"{len(spans)} spans, {len(records)} audit records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
