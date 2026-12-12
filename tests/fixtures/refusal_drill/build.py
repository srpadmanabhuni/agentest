"""Import a recorded refusal drill and write the traces derived from it (T5-002, T1-009, T1-007, T7-008, T5-004).

    python tests/fixtures/refusal_drill/build.py --import OUT/drill.otlp.json drill         # a run of record_drill.py
    DRILL_PARENT=1 ... then --import OUT/drill.otlp.json drill-parent                        # the run under an agent span
    python tests/fixtures/refusal_drill/build.py                                              # rewrite the derived traces
    python tests/fixtures/refusal_drill/build.py --check                                      # exit 1 if a committed file differs

The drill (recorded by ``record_drill.py``, see its docstring) is one tool, ``refund``, called three times by one agent
in one conversation: the first call runs, an operator suspends the agent and the second call is refused before it
runs (``error.type`` set, status ERROR, no result recorded), the operator lifts the suspension and the third call
runs. ``--import`` replaces what identifies the run or the machine with fixed placeholders (``_redact``): trace and
span ids, ``service.instance.id``, and a policy digest computed over a policy file that held local paths. Everything
else is as recorded.

The derived traces add what the recorder left out, as variants of the two recorded ones: every tool span carries
``gen_ai.tool.type``, and the refused span carries ``gen_ai.tool.call.result``, the refusal body the guard returned.
Nothing here calls a model or imports a framework.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRACES = HERE / "traces"
RECORDED = ("drill", "drill-parent")
DERIVED = {"drill-result": "drill", "drill-parent-result": "drill-parent"}

#: The body the guard returned for the refused call, as recorded (key order kept).
REFUSAL = {
    "success": False,
    "status": "blocked",
    "error": "AIRLOCK_BLOCK: Tool 'refund' blocked by guard 'quarantine': This agent is quarantined; a person must release it before it can act.",
    "block_reason": "guard_denied",
    "fix_hints": ["Stop and report; do not retry until the quarantine is lifted."],
    "metadata": {"function": "refund", "policy": "CallGuard", "guard": "quarantine"},
    "retryable": False,
}
INSTANCE_ID = "00000000-0000-4000-8000-000000000000"
POLICY_DIGEST = "0" * 64


def _spans(doc: dict) -> list[dict]:
    return [s for rs in doc["resourceSpans"] for ss in rs["scopeSpans"] for s in ss["spans"]]


def _redact(doc: dict) -> dict:
    """Fixed placeholders for what identifies the run or the machine; ids renumbered in start order."""
    out = copy.deepcopy(doc)
    ordered = sorted(_spans(out), key=lambda s: int(s["startTimeUnixNano"]))
    traces: dict[str, str] = {}
    spans: dict[str, str] = {}
    for span in ordered:
        traces.setdefault(span["traceId"], f"{len(traces) + 1:032x}")
        spans.setdefault(span["spanId"], f"{len(spans) + 1:016x}")
    for span in ordered:
        span["traceId"] = traces[span["traceId"]]
        span["spanId"] = spans[span["spanId"]]
        if span.get("parentSpanId"):
            span["parentSpanId"] = spans[span["parentSpanId"]]
        for attr in span["attributes"]:
            if attr["key"] == "airlock.policy_digest":
                attr["value"] = {"stringValue": POLICY_DIGEST}
    for resource_spans in out["resourceSpans"]:
        for attr in resource_spans.get("resource", {}).get("attributes", []):
            if attr["key"] == "service.instance.id":
                attr["value"] = {"stringValue": INSTANCE_ID}
    return out


def _with_result(doc: dict) -> dict:
    """``gen_ai.tool.type`` on every tool span, and the refusal body on the refused one."""
    out = copy.deepcopy(doc)
    tools = sorted((s for s in _spans(out) if s["name"].startswith("execute_tool")), key=lambda s: int(s["startTimeUnixNano"]))
    for span in tools:
        span["attributes"].append({"key": "gen_ai.tool.type", "value": {"stringValue": "function"}})
        if span.get("status", {}).get("code") == 2:
            span["attributes"].append({"key": "gen_ai.tool.call.result", "value": {"stringValue": json.dumps(REFUSAL)}})
    return out


def _text(doc: dict) -> str:
    return json.dumps(doc, indent=2) + "\n"


def _derived() -> dict[str, str]:
    """The derived traces whose recorded source is present."""
    out = {}
    for name, src in DERIVED.items():
        source = TRACES / f"{src}.otlp.json"
        if source.exists():
            out[name] = _text(_with_result(json.loads(source.read_text(encoding="utf-8"))))
    return out


def main(argv: list[str]) -> int:
    if argv[:1] == ["--import"]:
        source, name = Path(argv[1]), argv[2]
        if name not in RECORDED:
            print(f"name must be one of {RECORDED}")
            return 2
        (TRACES / f"{name}.otlp.json").write_text(_text(_redact(json.loads(source.read_text(encoding="utf-8")))), encoding="utf-8")
        argv = []
    stale = []
    for name in RECORDED:
        path = TRACES / f"{name}.otlp.json"
        if not path.exists():
            stale.append(f"{name}.otlp.json (missing: import it with --import)")
            continue
        text = path.read_text(encoding="utf-8")
        if _text(_redact(json.loads(text))) != text:
            stale.append(f"{name}.otlp.json (not redacted: import it with --import)")
    for name, text in _derived().items():
        path = TRACES / f"{name}.otlp.json"
        if "--check" in argv:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(path.name)
        else:
            path.write_text(text, encoding="utf-8")
    for name in stale:
        print(f"stale: {name}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
