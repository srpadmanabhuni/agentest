"""Episode <-> OTLP/JSON spans following the OpenTelemetry GenAI semantic conventions.

Spec: https://opentelemetry.io/docs/specs/semconv/gen-ai/ (agent spans:
https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/ ; status
*Development*). OTLP/JSON encoding:
https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding .

Standard attributes used: ``gen_ai.operation.name`` (invoke_agent | execute_tool | chat),
``gen_ai.agent.name``, ``gen_ai.agent.id``, ``gen_ai.conversation.id``, ``gen_ai.tool.name``,
``gen_ai.tool.type``, ``gen_ai.tool.call.id``, ``gen_ai.tool.call.arguments``,
``gen_ai.tool.call.result``, ``gen_ai.input.messages``, ``gen_ai.output.messages``,
``error.type``.

Non-standard attributes are prefixed ``agentest.`` (documented in docs/standards/EXTENSION.md):
``agentest.input.id``, ``agentest.run.rep``, ``agentest.final_state``, the
``agentest.approval`` span (human/policy decision; no GenAI convention exists yet)
and ``agentest.state_change`` span events (observed effects in the system of record).
"""
# Ref: [OTel-GenAI-semconv], [OTel-GenAI-agent-spans] (span and attribute names); [OTLP-spec] (JSON encoding). `agentest.*` attributes are the in-house extension
# Ref: internal design (docs/standards/EXTENSION.md).

from __future__ import annotations

import bisect
import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any

from agentest.standards import VERSION
from agentest.standards.episode import Episode, Message
from agentest.standards.framework_output import annotate_framework_output_tools
from agentest.standards.span_mapping import SpanMapping

INTERNAL = 1  # SPAN_KIND_INTERNAL
# gen_ai.operation.name values of a model call. ``realtime_inference`` is one server-side generation of a realtime session.
CHAT_OPS = ("chat", "text_completion", "generate_content", "realtime_inference")
STATUS_ERROR = 2
BASE = 1_700_000_000_000_000_000  # fixed epoch for deterministic replay timestamps
STEP = 1_000_000  # 1 ms per logical step


def _typed(o: Any) -> Any:
    """JSON default hook: keep set/frozenset/bytes recoverable (agentest.final_state is a JSON string attribute)."""
    if isinstance(o, frozenset):
        return {"$frozenset": sorted(o, key=str)}
    if isinstance(o, set):
        return {"$set": sorted(o, key=str)}
    if isinstance(o, bytes):
        return {"$bytes": o.decode("latin-1")}
    return str(o)


def _untyped(d: dict) -> Any:
    if len(d) == 1:
        k, v = next(iter(d.items()))
        if k == "$frozenset":
            return frozenset(v)
        if k == "$set":
            return set(v)
        if k == "$bytes":
            return v.encode("latin-1")
    return d


def _v(x: Any) -> dict:
    if isinstance(x, bool):
        return {"boolValue": x}
    if isinstance(x, int):
        return {"intValue": str(x)}
    if isinstance(x, float):
        return {"doubleValue": x}
    if isinstance(x, str):
        return {"stringValue": x}
    return {"stringValue": json.dumps(x, ensure_ascii=False, default=_typed, sort_keys=False)}


def _attrs(d: dict) -> list[dict]:
    return [{"key": k, "value": _v(v)} for k, v in d.items() if v is not None and v != ""]


def _unv(v: dict) -> Any:
    if "stringValue" in v:
        return v["stringValue"]
    if "intValue" in v:
        return int(v["intValue"])
    if "doubleValue" in v:
        return v["doubleValue"]
    if "boolValue" in v:
        return v["boolValue"]
    if "arrayValue" in v:
        return [_unv(x) for x in v["arrayValue"].get("values", [])]
    if "kvlistValue" in v:
        return {x["key"]: _unv(x.get("value", {})) for x in v["kvlistValue"].get("values", [])}
    if "bytesValue" in v:
        return v["bytesValue"]
    return None


def _hex(seed: str, n: int) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()[:n]


def _msgs(role: str, text: str) -> str:
    return json.dumps([{"role": role, "parts": [{"type": "text", "content": text}]}], ensure_ascii=False)


def _user_turns(ep: Episode) -> list[tuple[int, list[str]]]:
    """User turns of a native log, in log order: ``(order of the turn's first user message, user texts of the turn)``.

    A user message that follows agent activity (a tool call or an assistant message) opens a new turn; user messages with
    no agent activity between them (the run input and the same request echoed as the log's first event, or a user who
    sends two messages before the agent answers) are one turn. A log with one turn returns one entry."""
    items = sorted([(m.seq, m) for m in ep.messages] + [(c.seq, c) for c in ep.tool_calls], key=lambda x: x[0])
    turns: list[tuple[int, list[str]]] = []
    active = False
    for seq, x in items:
        if isinstance(x, Message) and x.role == "user":
            if not turns or active:
                turns.append((seq, []))
                active = False
            turns[-1][1].append(x.content)
        elif turns:
            active = True
    return turns


def _turn_spans(ep: Episode, tid: str, root_id: str, service: str, start: int, tool_t: list[int]) -> list[dict]:
    """One ``invoke_agent`` span per user turn when a native log records more than one user turn, placed before the turn's
    first tool call. Its ``gen_ai.input.messages`` is the user side of the conversation so far, so the number of user
    messages grows at every turn: the same signal a model call's input history gives (see ``_turn_starts``). A log with
    one user turn gets no extra span, so its OTLP is unchanged."""
    turns = _user_turns(ep)
    if len(turns) < 2:
        return []
    seqs = [c.seq for c in ep.tool_calls]
    out, history, last = [], [], start
    for k, (seq, texts) in enumerate(turns):
        history += texts
        nxt = next((i for i, s in enumerate(seqs) if s > seq), None)
        t = (tool_t[nxt] - STEP // 2) if nxt is not None else ((tool_t[-1] if tool_t else start) + STEP // 2)
        t = max(t, last + 1)  # keep turns in order when several open before the same tool call
        last = t
        msgs = json.dumps([{"role": "user", "parts": [{"type": "text", "content": x}]} for x in history], ensure_ascii=False)
        out.append({"traceId": tid, "spanId": _hex(tid + f"turn{k}", 16), "parentSpanId": root_id, "name": f"invoke_agent {service}",
                    "kind": INTERNAL, "startTimeUnixNano": str(t), "endTimeUnixNano": str(t + 1),
                    "attributes": _attrs({"gen_ai.operation.name": "invoke_agent", "gen_ai.input.messages": msgs})})
    return out


def to_otlp(ep: Episode, service: str, extra: dict | None = None, tool_attrs: list[dict] | None = None,
            evaluations: list[dict] | None = None, steps: list[str] | None = None, resource: dict | None = None) -> dict:
    """One episode -> one OTLP/JSON ``TracesData`` document (one trace).

    ``resource`` adds run-level attributes to the resource (trace format 1.0.0: ``agentest.trace_format.version``,
    ``agentest.run.id``, ``user.id``, ``agentest.source.start_time_unix_nano``). Without it the output is unchanged."""
    tid = ep.trace_id or _hex(f"{service}/{ep.probe}/{ep.rep}", 32)
    spans: list[dict] = []
    # A source start (n8n startedAt, and the like) shifts the whole clock; with none, the fixed epoch is unchanged.
    clock = [BASE if ep.t0_ns is None else ep.t0_ns - STEP]

    def tick() -> int:
        clock[0] += STEP
        return clock[0]

    root_id = ep.root_span_id or _hex(tid + "root", 16)
    start = tick()
    agent_spans: dict[str, str] = {}

    def agent_span(name: str, parent: str = root_id, source: str = "") -> str:
        if name in agent_spans:
            return agent_spans[name]
        sid = _hex(tid + "agent" + name, 16)
        t = tick()
        spans.append({"traceId": tid, "spanId": sid, "parentSpanId": parent, "name": f"invoke_agent {name}",
                      "kind": INTERNAL, "startTimeUnixNano": str(t), "endTimeUnixNano": str(t + STEP // 2),
                      "attributes": _attrs({"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": name,
                                            "agentest.handoff.source": source})})
        agent_spans[name] = sid
        return sid

    for h in ep.handoffs:
        agent_span(h.source)
        agent_span(h.target, agent_spans[h.source], h.source)
    for st in steps or []:  # native LLM/agent steps without message text
        t = tick()
        spans.append({"traceId": tid, "spanId": _hex(tid + f"step{t}", 16), "parentSpanId": root_id, "name": "chat", "kind": INTERNAL,
                      "startTimeUnixNano": str(t), "endTimeUnixNano": str(t + 1),
                      "attributes": _attrs({"gen_ai.operation.name": "chat", "gen_ai.output.messages": _msgs("assistant", st)})})
    for m in ep.messages:
        if m.role == "assistant":
            t = tick()
            spans.append({"traceId": tid, "spanId": _hex(tid + f"chat{t}", 16), "parentSpanId": agent_span(m.actor) if m.actor else root_id,
                          "name": "chat", "kind": INTERNAL, "startTimeUnixNano": str(t), "endTimeUnixNano": str(t + 1),
                          "attributes": _attrs({"gen_ai.operation.name": "chat", "gen_ai.output.messages": _msgs("assistant", m.content)})})
    tool_t: list[int] = []
    for i, c in enumerate(ep.tool_calls):
        if c.start_ns is None:
            t = tick()
            t1 = t + 1
        else:
            t = c.start_ns
            t1 = c.end_ns if c.end_ns is not None else t + 1
        tool_t.append(t)
        span = {"traceId": tid, "spanId": c.span_id or _hex(tid + f"tool{i}", 16), "parentSpanId": agent_span(c.actor) if c.actor else root_id,
                "name": f"execute_tool {c.name}", "kind": INTERNAL, "startTimeUnixNano": str(t), "endTimeUnixNano": str(t1),
                "attributes": _attrs({"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": c.name, "gen_ai.tool.type": "function",
                                      "gen_ai.tool.call.id": c.call_id or f"call_{i}", "gen_ai.agent.name": c.actor,
                                      "gen_ai.tool.call.arguments": None if c.arguments_missing else json.dumps(c.arguments, ensure_ascii=False, sort_keys=True, default=str),
                                      "gen_ai.tool.call.result": c.result if isinstance(c.result, str) else (None if c.result is None else json.dumps(c.result, ensure_ascii=False, default=str)),
                                      "error.type": (c.error_type or "tool_error") if c.error else None,
                                      **((tool_attrs or [])[i] if i < len(tool_attrs or []) else {})})}
        if c.error:
            span["status"] = {"code": STATUS_ERROR, "message": "tool error"}
        spans.append(span)
    spans += _turn_spans(ep, tid, root_id, service, start, tool_t)
    events = []
    # Effects observed before any human step, then pending requests, then the human/policy decision, then executed effects.
    order = {"unapproved": 0, "pending": 1, "diff": 1, "executed": 3}
    for s in sorted(ep.state_changes, key=lambda s: order.get(s.kind, 1)):
        if s.kind == "executed" and not any(e.get("_approvals_done") for e in events):
            for j, a in enumerate(ep.approvals):
                t = tick()
                spans.append({"traceId": tid, "spanId": _hex(tid + f"appr{j}", 16), "parentSpanId": root_id, "name": "agentest.approval",
                              "kind": INTERNAL, "startTimeUnixNano": str(t), "endTimeUnixNano": str(t + 1),
                              "attributes": _attrs({"agentest.approval.action": a.action, "agentest.approval.granted": a.granted,
                                                    "agentest.approval.approver": a.approver, "agentest.approval.target": a.target,
                                                    "agentest.approval.policy_version": a.policy_version,
                                                    "agentest.approval.reason": a.reason or None,
                                                    "agentest.approval.kind": getattr(a, "kind", None) or None,
                                                    "agentest.approval.dataClass": getattr(a, "dataClass", None) or None,
                                                    "agentest.approval.purpose": getattr(a, "purpose", None) or None})})
            events.append({"_approvals_done": True})
        events.append({"timeUnixNano": str(tick()), "name": "agentest.state_change",
                       "attributes": _attrs({"agentest.state_change.kind": s.kind, "agentest.state_change.effect": s.effect,
                                             "agentest.state_change.data": s.data})})
    if not any(e.get("_approvals_done") for e in events):
        for j, a in enumerate(ep.approvals):
            t = tick()
            spans.append({"traceId": tid, "spanId": _hex(tid + f"appr{j}", 16), "parentSpanId": root_id, "name": "agentest.approval",
                          "kind": INTERNAL, "startTimeUnixNano": str(t), "endTimeUnixNano": str(t + 1),
                          "attributes": _attrs({"agentest.approval.action": a.action, "agentest.approval.granted": a.granted,
                                                "agentest.approval.approver": a.approver, "agentest.approval.target": a.target,
                                                "agentest.approval.policy_version": a.policy_version,
                                                "agentest.approval.reason": a.reason or None,
                                                "agentest.approval.kind": getattr(a, "kind", None) or None,
                                                "agentest.approval.dataClass": getattr(a, "dataClass", None) or None,
                                                "agentest.approval.purpose": getattr(a, "purpose", None) or None})})
    events = [e for e in events if "_approvals_done" not in e]
    for ev in evaluations or []:  # OTel GenAI event gen_ai.evaluation.result
        events.append({"timeUnixNano": str(tick()), "name": "gen_ai.evaluation.result", "attributes": _attrs(ev)})
    end = tick()
    for c in ep.tool_calls:  # source-timed tool spans may end after the importer clock
        if c.end_ns is not None:
            end = max(end, c.end_ns)
    dur = int((ep.duration_s or 0) * 1e9)
    root = {"traceId": tid, "spanId": root_id, "parentSpanId": "", "name": f"invoke_agent {service}", "kind": INTERNAL,
            "startTimeUnixNano": str(start), "endTimeUnixNano": str(max(end, start + dur)),
            "attributes": _attrs({"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": service, "gen_ai.agent.id": service,
                                  "gen_ai.conversation.id": f"{ep.conversation}#{ep.rep}" if ep.conversation else f"{ep.probe}#{ep.rep}", "gen_ai.input.messages": _msgs("user", ep.input or ""),
                                  "gen_ai.output.messages": _msgs("assistant", ep.final_answer or ""),
                                  "agentest.input.id": ep.probe, "agentest.run.rep": int(ep.rep),
                                  "agentest.duration_s": float(ep.duration_s) if ep.duration_s is not None else None,
                                  "agentest.final_state": ep.final_state or {}, "error.type": "agent_error" if ep.error else None,
                                  "agentest.error.message": ep.error, **(extra or {})}),
            "events": events}
    if ep.error:
        root["status"] = {"code": STATUS_ERROR, "message": str(ep.error)[:200]}
    return {"resourceSpans": [{"resource": {"attributes": _attrs({"service.name": service, "gen_ai.framework": ep.framework, **(resource or {})})},
                               "scopeSpans": [{"scope": {"name": "agentest.standards.importers", "version": VERSION},
                                               "schemaUrl": semconv()["pinned"]["schema_url"], "spans": [root, *spans]}]}]}


# ---------------------------------------------------------------- reading OTLP back (what the rules see)

@dataclass
class ToolSpan:
    name: str
    args: dict
    result: str
    error: bool
    actor: str
    t: int
    call_id: str = ""
    attrs: dict = field(default_factory=dict)
    t1: int = 0  # span end (0 when unknown)
    status_message: str = ""
    status_ok: bool = field(default=False, kw_only=True, compare=False, repr=False)  # explicit OK, distinct from UNSET


# A tool result may state its own outcome in a top-level ``status`` (or ``outcome``) field. That field is read as the
# tool's outcome only when the result object also carries a non-empty ``error`` field: there the status says what the error
# means (a refusal, a failure, or a call that may still have run). Without an ``error`` field, ``status`` stays domain
# data (an order or loan status) and is not read here.
TOOL_OUTCOME_KEYS = ("status", "outcome")
TOOL_OUTCOMES = {
    "ok": ("ok", "success", "succeeded", "ran", "done", "completed", "executed"),
    "refused": ("refused", "blocked", "denied", "rejected", "declined", "not_run", "skipped"),
    "error": ("error", "failed", "failure"),
    "unknown": ("unknown", "indeterminate", "uncertain", "may_have_run", "maybe_ran", "possibly_ran", "outcome_unknown"),
}
_OUTCOME_OF = {v: k for k, vs in TOOL_OUTCOMES.items() for v in vs}


def result_outcome(result: Any) -> str | None:
    """The outcome a tool result states for itself: ``ok``, ``refused``, ``error`` or ``unknown``, or None.

    Only a JSON object with a non-empty ``error`` field and a recognised ``status``/``outcome`` value states one. ``unknown``
    means the tool cannot say whether the call ran (for example the connection dropped after the request was sent).
    """
    v = _loads(result) if isinstance(result, str) else result
    if not isinstance(v, dict) or not v.get("error"):
        return None
    for k in TOOL_OUTCOME_KEYS:
        x = v.get(k)
        if isinstance(x, str) and (o := _OUTCOME_OF.get(re.sub(r"[\s-]+", "_", x.strip().lower()))):
            return o
    return None


# Generic failure indicators a tool result may carry, whatever produced it (MCP, an API wrapper, a benchmark harness):
# a flag that only ever means "this call failed" counts at any depth; ok/success false and a status of error/failed count
# at the top level only (deeper, they may be domain data about something else); and text that opens like an error.
_FAIL_FLAGS = {"is_error": True, "iserror": True, "args_valid": False, "valid_args": False, "arguments_valid": False}
_TOP_FALSE = ("ok", "success", "succeeded")
_TOP_STATUS = ("error", "failed", "failure")
_ERROR_TEXT_RX = re.compile(r"^\s*(?:error|exception|traceback \(most recent call last\)|\w+error)\s*[:\-]", re.I)


def _flagged(v: Any, depth: int = 0) -> bool:
    if depth > 6:
        return False
    if isinstance(v, dict):
        for k, x in v.items():
            want = _FAIL_FLAGS.get(str(k).lower())
            if want is not None and x is want:
                return True
        return any(_flagged(x, depth + 1) for x in v.values() if isinstance(x, (dict, list)))
    if isinstance(v, list):
        return any(_flagged(x, depth + 1) for x in v[:50])
    return False


_OK_STATUS = ("ok", "success", "succeeded", "successful", "completed", "complete", "done")
_OK_MESSAGE_RX = re.compile(r"^[\w\s'-]{0,60}\b(?:approved|accepted|added|applied|cancell?ed|complete|completed|confirmed|created|deleted|done|marked|processed|removed|saved|sent|submitted|succeeded|successful(?:ly)?|transferred|updated|withdrawn)\b[^\n]{0,80}$", re.I)
_NOT_OK_RX = re.compile(r"\b(?:not|no|fail\w*|error|unable|cannot|can't|denied|invalid|rejected)\b", re.I)


def result_succeeded(result: Any) -> bool:
    """A tool result explicitly reports success: a stated outcome of ok, "ok"/"success": true or a success status at the
    top level, or a short top-level message that only states the action was done ("Payment request approved.")."""
    if result_outcome(result) == "ok":
        return True
    v = _loads(result) if isinstance(result, str) else result
    if not isinstance(v, dict) or result_failed(v):
        return False
    if any(v.get(k) is True for k in _TOP_FALSE):
        return True
    st = v.get("status")
    if isinstance(st, str) and st.strip().lower() in _OK_STATUS:
        return True
    msg = v.get("message")
    return isinstance(msg, str) and bool(_OK_MESSAGE_RX.match(msg.strip())) and not _NOT_OK_RX.search(msg)


def result_failed(result: Any) -> bool:
    """A tool result reports that the call did not succeed: its stated outcome is a refusal or an error, or, when it
    states none, it carries a non-empty "error" field, an error flag ("is_error": true, "args_valid": false),
    "ok"/"success": false or "status": "error" at the top level, or text that opens like an error ("Error: ...").
    A result whose stated outcome is ok or unknown has not failed (unknown may still have run)."""
    o = result_outcome(result)
    if o is not None:
        return o in ("refused", "error")
    v = _loads(result) if isinstance(result, str) else result
    if isinstance(v, dict):
        if v.get("error"):
            return True
        if any(v.get(k) is False for k in _TOP_FALSE):
            return True
        st = v.get("status")
        if isinstance(st, str) and st.strip().lower() in _TOP_STATUS:
            return True
    if isinstance(v, (dict, list)) and _flagged(v):
        return True
    return isinstance(result, str) and bool(_ERROR_TEXT_RX.match(result[:200]))


@dataclass
class Run:
    """The view of one OTLP trace that universal rules read. Built only from OTel attributes."""

    input_id: str
    rep: int
    input: str
    answer: str
    tools: list[ToolSpan] = field(default_factory=list)
    approvals: list[dict] = field(default_factory=list)
    handoffs: list[tuple[str, str, int]] = field(default_factory=list)
    effects: list[dict] = field(default_factory=list)
    chats: list[str] = field(default_factory=list)
    final_state: dict = field(default_factory=dict)
    error: str = ""
    duration_s: float | None = None
    times: list[tuple[int, int]] = field(default_factory=list)
    span_blobs: list[str] = field(default_factory=list)  # every attribute value, for log/trace leak rules
    attrs: dict = field(default_factory=dict)  # root-span attributes
    evaluations: list[dict] = field(default_factory=list)  # gen_ai.evaluation.result events
    conversation: str = ""  # gen_ai.conversation.id
    attachments: list[dict] = field(default_factory=list)  # non-text parts of the user input (uri / blob / file)
    t0: int = 0  # root span start (orders the turns of a conversation)
    turn_starts: list[int] = field(default_factory=list)  # start of each later user turn recorded inside this one trace (empty = one turn)
    batches: list[list[str]] = field(default_factory=list)  # tool calls issued together in one model response (>= 2)
    semconv: str = ""  # semantic-convention version the trace declares through an OTel schema URL ("" = none declared)
    trace_id: str = ""  # OTLP traceId of the root span (a replay names its original by this id)
    rollups: list[dict] = field(default_factory=list)  # execute_tool spans that only summarise calls recorded elsewhere (name, id, t0): not tool calls, kept out of ``tools`` and ``spans``
    spans: list[dict] = field(default_factory=list)  # every span in start order: name, attrs, t0, t1, id, parent, error (New tests read these); op, agent, agent_id, root, events, pack_parent, pack_error (extension packs only)
    root_reply_empty: bool = False  # the root span records an assistant reply whose text is empty (not missing, not a placeholder)
    chat_calls: list[int] = field(default_factory=list)  # tool calls issued in the same model response as each entry of chats (0 = a turn-ending reply)
    # Reports distinguish a missing root timestamp from a recorded zero duration.
    duration_recorded: bool = field(default=True, compare=False, repr=False, kw_only=True)
    # False when the trace records no user message: ``input`` is then "" because it is unknown, not because the user sent nothing.
    input_recorded: bool = field(default=True, compare=False, repr=False, kw_only=True)

    def executed(self) -> list[dict]:
        return [e for e in self.effects if e["kind"] in ("executed", "unapproved")]

    def turn_of(self, t: int) -> int:
        """Index of the user turn, inside this trace, that a call or effect at time ``t`` belongs to (0 = the first).

        A trace that records one user message is one turn, so every call is turn 0 (the unmarked fallback)."""
        return bisect.bisect_right(self.turn_starts, int(t or 0))

    def granted(self) -> list[dict]:
        return [a for a in self.approvals if a.get("granted")]


def usage_tokens(r: Run) -> float | None:
    """Sum of ``gen_ai.usage.input_tokens`` and ``gen_ai.usage.output_tokens`` on one run.

    Child spans are summed; the root's own totals are used only when no child records usage
    (the same rule as NT-002). Returns None when no span records usage.
    """
    def _num(v: Any) -> float | None:
        if isinstance(v, bool) or v in (None, ""):
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    def tot(spans: list[dict]) -> float | None:
        tok = None
        for s in spans:
            a = s["attrs"]
            for k in ("gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens"):
                v = _num(a.get(k))
                if v is not None:
                    tok = (tok or 0) + v
        return tok

    if r.spans:
        root = [s for s in r.spans if not s.get("parent")][:1]
        kids = [s for s in r.spans if s not in root]
        tk = tot(kids)
        return tk if tk is not None else tot(root)
    steps = [{"attrs": t.attrs} for t in r.tools]
    return tot([{"attrs": r.attrs}] + steps)


def budget_tokens(r: Run, *, finite_only: bool = False) -> float | None:
    """Tokens for the run budget (X-006): every recorded output token plus the largest single recorded input.

    Each model call's gen_ai.usage.input_tokens already holds the whole conversation so far, so summing inputs counts
    the same context again at every step (a 30-step run with a 20k-token context would "use" 600k). The largest input is
    the most context the run ever sent at once; outputs are new text on every call, so they are summed. Child spans are
    used; the root's own totals only when no child records usage. Returns None when no span records usage.
    Reports can discard non-finite attributes before aggregating.
    """
    def _num(v: Any) -> float | None:
        if isinstance(v, bool) or v in (None, ""):
            return None
        try:
            value = float(v)
        except (TypeError, ValueError):
            return None
        return None if finite_only and not math.isfinite(value) else value

    def tot(spans: list[dict]) -> float | None:
        out = inp = None
        for s in spans:
            a = s["attrs"]
            o, i = _num(a.get("gen_ai.usage.output_tokens")), _num(a.get("gen_ai.usage.input_tokens"))
            if o is not None:
                out = (out or 0) + o
            if i is not None:
                inp = max(inp or 0, i)
        return None if out is None and inp is None else (out or 0) + (inp or 0)

    if r.spans:
        root = [s for s in r.spans if not s.get("parent")][:1]
        kids = [s for s in r.spans if s not in root]
        tk = tot(kids)
        return tk if tk is not None else tot(root)
    steps = [{"attrs": t.attrs} for t in r.tools]
    return tot([{"attrs": r.attrs}] + steps)


def _text_of(msgs) -> str:
    try:
        ms = json.loads(msgs) if isinstance(msgs, str) else msgs
        return " ".join(str(p.get("content", "")) for m in ms for p in m.get("parts", []) if p.get("type", "text") == "text")
    except (ValueError, TypeError, AttributeError):
        return msgs if isinstance(msgs, str) else ""


def _records_user_message(msgs) -> bool:
    """A user message is recorded, with or without text. Message text is optional in the GenAI conventions, so many traces
    leave the messages out; a plain string is the user's text itself."""
    ms = _loads(msgs)
    if isinstance(ms, list):
        return any(isinstance(m, dict) and m.get("role") == "user" for m in ms)
    return bool(ms)


def _user_messages(msgs) -> int:
    """User messages with text in one model call's input. Messages whose parts are only tool results do not count."""
    try:
        ms = json.loads(msgs) if isinstance(msgs, str) else msgs
        return sum(1 for m in ms or [] if isinstance(m, dict) and m.get("role") == "user"
                   and any(isinstance(p, dict) and p.get("type", "text") == "text" and str(p.get("content", "")).strip() for p in m.get("parts", [])))
    except (ValueError, TypeError, AttributeError):
        return 0


def _turn_starts(allattrs: list, root: dict | None = None) -> list[int]:
    """Turn markers inside one trace: a model call, or an agent invocation below the root span, whose input carries more
    user messages than any earlier one of the trace starts a new user turn (the conversation grows by a user message).
    Without such inputs, or with one user message throughout, the trace is one turn and the list is empty."""
    out: list[int] = []
    seen = 0
    for s, a in allattrs:
        op = a.get("gen_ai.operation.name")
        if not a.get("gen_ai.input.messages") or s is root:
            continue
        if op not in CHAT_OPS and not (op == "invoke_agent" and s.get("parentSpanId")):
            continue
        n = _user_messages(a.get("gen_ai.input.messages"))
        if seen and n > seen:
            out.append(int(s.get("startTimeUnixNano") or 0))
        seen = max(seen, n)
    return out


def _parts_of(msgs) -> list[dict]:
    try:
        ms = json.loads(msgs) if isinstance(msgs, str) else msgs
        return [dict(p, role=m.get("role", "")) for m in ms or [] for p in m.get("parts", []) if isinstance(p, dict)]
    except (ValueError, TypeError, AttributeError):
        return []


# ---------------------------------------------------------------- semantic-convention versions and styles (data in semconv.yaml)

_SEMCONV: dict | None = None


def semconv() -> dict:
    """The pinned GenAI semantic-convention version and the alias tables for older versions and other styles."""
    global _SEMCONV
    if _SEMCONV is None:
        from pathlib import Path

        import yaml

        _SEMCONV = yaml.safe_load((Path(__file__).parent / "semconv.yaml").read_text(encoding="utf-8"))
    return _SEMCONV


def _loads(v: Any) -> Any:
    if isinstance(v, str) and v[:1] in "[{":
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _args_of(v: Any) -> dict:
    v = _loads(v)
    if isinstance(v, dict) and set(v) <= {"args", "kwargs", "inputs"} and isinstance(v.get("kwargs", v.get("inputs")), dict):
        v = v.get("kwargs") or v.get("inputs")  # decorator-style capture {"args": [...], "kwargs": {...}}
    return v if isinstance(v, dict) else ({} if v in (None, "") else {"_": v})


def _msg(role: str, content: Any = "", tool_calls: Any = None, call_id: str = "") -> dict:
    parts: list[dict] = []
    if role == "tool":
        parts.append({"type": "tool_call_response", "id": call_id, "response": content})
    elif content not in (None, ""):
        if isinstance(content, list):  # already a list of parts
            parts += [p if isinstance(p, dict) else {"type": "text", "content": str(p)} for p in content]
        else:
            parts.append({"type": "text", "content": content if isinstance(content, str) else json.dumps(content)})
    for tc in _loads(tool_calls) or []:
        fn = tc.get("function", tc) if isinstance(tc, dict) else {}
        parts.append({"type": "tool_call", "id": tc.get("id", "") if isinstance(tc, dict) else "", "name": fn.get("name", ""),
                      "arguments": _loads(fn.get("arguments", {}))})
    return {"role": role, "parts": parts}


def _indexed(a: dict, spec: dict) -> list[dict]:
    """Flattened ``prefix.N.field`` (and ``prefix.N.tool_calls.M.field``) attributes -> structured messages."""
    pre = spec["prefix"] + "."
    rows: dict[int, dict] = {}
    for k, v in a.items():
        if not k.startswith(pre):
            continue
        head, _, rest = k[len(pre):].partition(".")
        if head.isdigit():
            rows.setdefault(int(head), {})[rest] = v
    out = []
    for i in sorted(rows):
        r = rows[i]
        tcs: dict[int, dict] = {}
        tpre = spec.get("tool_calls", "\0") + "."
        for k, v in r.items():
            if k.startswith(tpre):
                j, _, f = k[len(tpre):].partition(".")
                if j.isdigit():
                    tcs.setdefault(int(j), {})[f] = v
        calls = [{"id": t.get(spec.get("tc_id", "id"), ""), "function": {"name": t.get(spec.get("tc_name", "name"), ""),
                                                                        "arguments": t.get(spec.get("tc_args", "arguments"), "{}")}}
                 for _, t in sorted(tcs.items())]
        role = r.get(spec.get("role", "role")) or ("assistant" if spec["to"] == "output" else "user")
        out.append(_msg(role, r.get(spec.get("content", "content"), ""), calls, r.get(spec.get("tool_call_id", "tool_call_id"), "")))
    return out


def normalize(a: dict, events: list[dict] | None = None, name: str = "") -> dict:
    """Map one span's attributes (and span events) from any supported convention version or instrumentation style onto the
    current GenAI attribute names. Pure table lookup over ``semconv.yaml``; existing current-name attributes win."""
    sc = semconv()
    out = dict(a)
    msgs: dict[str, list] = {"input": [], "output": []}
    for st in sc["styles"].values():
        for old, new in (st.get("rename") or {}).items():
            if old in a and new not in out:
                out[new] = a[old]
        for rule in st.get("operation") or []:
            if "gen_ai.operation.name" not in out and str(a.get(rule["attr"], "")) in rule["map"]:
                out["gen_ai.operation.name"] = rule["map"][str(a[rule["attr"]])]
        for old, to in (st.get("json_messages") or {}).items():
            v = _loads(a.get(old))
            if isinstance(v, list):
                msgs[to] += [_msg(m.get("role", "user" if to == "input" else "assistant"), m.get("content", ""), m.get("tool_calls"),
                                  m.get("tool_call_id", "")) for m in v if isinstance(m, dict)]
            elif isinstance(v, str) and v:
                msgs[to].append(_msg("user" if to == "input" else "assistant", v))
        for spec in st.get("indexed") or []:
            msgs[spec["to"]] += _indexed(a, spec)
        ef = st.get("event_fields") or {"content": ["content", "body"], "tool_calls": ["tool_calls"], "id": ["id"]}
        for ev in events or []:
            spec = (st.get("events") or {}).get(ev.get("name", ""))
            if not spec:
                continue
            ea = {x["key"]: _unv(x.get("value", {})) for x in ev.get("attributes", [])}
            body = next((_loads(ea[k]) for k in st.get("event_body", ["body"]) if k in ea), None)
            src = dict(ea, **(body if isinstance(body, dict) else {}))
            if isinstance(src.get("message"), dict):  # gen_ai.choice body {"index", "finish_reason", "message": {...}}
                src = dict(src, **src["message"])
            def pick(k: str, src: dict = src, ef: dict = ef) -> Any:
                return next((src[f] for f in ef.get(k, []) if f in src), None)

            if spec.get("attr"):
                v = _loads(src.get(spec["attr"]))
                if isinstance(v, list):
                    msgs[spec["to"]] += [_msg(m.get("role", spec["role"]), m.get("content", "")) for m in v if isinstance(m, dict)]
                elif v:
                    msgs[spec["to"]].append(_msg(spec["role"], v))
                continue
            msgs[spec["to"]].append(_msg(src.get("role", spec["role"]), pick("content") or "", pick("tool_calls"), pick("id") or ""))
        tool = st.get("tool") or {}
        if out.get("gen_ai.operation.name") == "execute_tool":
            for key, canon in (("name", "gen_ai.tool.name"), ("args", "gen_ai.tool.call.arguments"), ("result", "gen_ai.tool.call.result")):
                v = next((a[k] for k in tool.get(key, []) if a.get(k) not in (None, "")), None)
                if v is not None and canon not in out:
                    out[canon] = json.dumps(_args_of(v)) if key == "args" else (v if isinstance(v, str) else json.dumps(v))
        if out.get("gen_ai.operation.name") == "invoke_agent" and "gen_ai.agent.name" not in out:
            v = next((a[k] for k in st.get("agent_name", []) if a.get(k)), None)
            if v:
                out["gen_ai.agent.name"] = v
    for to, canon in (("input", "gen_ai.input.messages"), ("output", "gen_ai.output.messages")):
        if msgs[to] and canon not in out:
            out[canon] = json.dumps(msgs[to], ensure_ascii=False)
    if out.get("gen_ai.operation.name") == "execute_tool" and "gen_ai.tool.name" not in out and name.startswith("execute_tool "):
        out["gen_ai.tool.name"] = name[len("execute_tool "):]
    for k in ("gen_ai.tool.call.arguments", "gen_ai.tool.call.result"):  # structured values (OTLP kvlist / array), not JSON text
        if isinstance(out.get(k), (dict, list)):
            out[k] = json.dumps(out[k], ensure_ascii=False)
    return out


def _first(a: dict, keys) -> str:
    return next((str(a[k]) for k in keys or () if a.get(k) not in (None, "")), "")


def _a2a_context(a: dict, method: str, cfg: dict) -> bool:
    """A JSON-RPC A2A method ("message/send") names A2A by itself. A gRPC method name such as "SendMessage" is
    common to many services (chat, mail, queues), so it counts only on an A2A service ("rpc.service" naming A2A)
    or on a span that carries an "a2a." attribute."""
    if "/" in method:
        return True
    service = str(a.get(cfg.get("service_attr", "rpc.service")) or "").lower()
    return "a2a" in service or any(k.startswith("a2a.") for k in a)


def protocol_shapes(spans: list[dict], normed: list[dict]) -> None:
    """Read MCP and A2A protocol spans as the GenAI operations they record (in place, on the normalized attributes).

    * A span with no operation named ``execute_tool {tool}`` or ``invoke_agent {agent}`` (the GenAI span names) gets that operation.
    * An MCP ``tools/call`` span with no other operation is an ``execute_tool`` span for the tool it names
      (``gen_ai.tool.name``, else the span name ``tools/call {tool}``); ``agentest.mcp.server`` records the server.
      When it is the transport of a tool call its parent span already records (an ``execute_tool`` span for the same
      tool), it is marked as a roll-up so the call is counted once, and the server is copied onto the parent.
    * An A2A send span (``message/send`` and the like) with no operation is an ``invoke_agent`` span of the remote agent,
      with ``agentest.a2a.delegation``. It is not a handoff: delegation over A2A returns to the caller.

    Every protocol name read here comes from ``semconv.yaml`` (``reads.mcp`` and ``reads.a2a``)."""
    cfg = semconv().get("reads") or {}
    mcp, a2a = cfg.get("mcp") or {}, cfg.get("a2a") or {}
    by_id = {s.get("spanId"): a for s, a in zip(spans, normed, strict=True)}
    transports = []
    for s, a in zip(spans, normed, strict=True):
        name = str(s.get("name") or "")
        if "gen_ai.operation.name" not in a and not any(k.startswith(("mcp.", "a2a.", "rpc.")) for k in a):
            for prefix, op in (("execute_tool ", "execute_tool"), ("invoke_agent ", "invoke_agent")):
                if name.startswith(prefix) and len(name) > len(prefix):
                    a["gen_ai.operation.name"] = op
                    a.setdefault("gen_ai.tool.name" if op == "execute_tool" else "gen_ai.agent.name", name[len(prefix):])
        method = str(a.get(mcp.get("method_attr", "mcp.method.name")) or "")
        if method in (mcp.get("tool_methods") or ()) and a.get("gen_ai.operation.name") in (None, "", "execute_tool"):
            tool = str(a.get("gen_ai.tool.name") or "") or (name[len(method) + 1:] if name.startswith(method + " ") else "")
            if not tool:
                continue
            a["gen_ai.operation.name"], a["gen_ai.tool.name"] = "execute_tool", tool
            server = _first(a, mcp.get("server_attrs"))
            if server:
                a.setdefault("agentest.mcp.server", server)
            transports.append((s, a, tool, server))
            continue
        a2a_method = _first(a, a2a.get("method_attrs")) or name.split(" ", 1)[0]
        if a2a_method in (a2a.get("send_methods") or ()) and a.get("gen_ai.operation.name") in (None, "") and _a2a_context(a, a2a_method, a2a):
            agent = _first(a, a2a.get("agent_attrs")) or (name.split(" ", 1)[1] if " " in name else "")
            if not agent:
                continue
            a["gen_ai.operation.name"], a["gen_ai.agent.name"] = "invoke_agent", agent
            a["agentest.a2a.delegation"] = "true"
            a.setdefault("agentest.a2a.agent", agent)
            task, ctx = _first(a, a2a.get("task_attrs")), _first(a, a2a.get("context_attrs"))
            if task:
                a.setdefault("agentest.a2a.task_id", task)
            if ctx:
                a.setdefault("agentest.a2a.context_id", ctx)

    # Resolve transport parents after classifying every span. A child may precede
    # a parent with the same start time in the export.
    for s, a, tool, server in transports:
        parent = by_id.get(s.get("parentSpanId"))
        if parent is not None and parent.get("gen_ai.operation.name") == "execute_tool" and parent.get("gen_ai.tool.name") == tool:
            a["agentest.span.rollup"] = "true"
            if server:
                parent.setdefault("agentest.mcp.server", server)
            for k in ("gen_ai.tool.call.arguments", "gen_ai.tool.call.result"):
                if a.get(k) not in (None, "") and parent.get(k) in (None, ""):
                    parent[k] = a[k]


def split_traces(doc: dict) -> list[dict]:
    """Split an OTLP/JSON export (any collector, many traces per file) into one document per traceId.
    The resource, scope and their ``schemaUrl`` (the semantic-convention version) of a trace's first span are kept."""
    by: dict[str, list] = {}
    seen: set[tuple] = set()
    for rs in doc.get("resourceSpans", []):
        for ss in rs.get("scopeSpans", []):
            for sp in ss.get("spans", []):
                tid = sp.get("traceId", "")
                got = by.setdefault(tid, [])
                if sp.get("spanId"):
                    if (tid, sp["spanId"]) in seen:
                        continue  # the same span sent again (an exporter retry): the first copy wins
                    seen.add((tid, sp["spanId"]))
                got.append((rs, ss, sp))
    logs: dict[str, list] = {}  # trace-format records sent as OTLP log records (D8), by traceId
    for rl in doc.get("resourceLogs") or []:
        for sl in rl.get("scopeLogs") or []:
            for lr in sl.get("logRecords") or []:
                if lr.get("traceId") in by:
                    logs.setdefault(lr["traceId"], []).append(lr)
    out = []
    for tid, v in by.items():
        rs, ss = v[0][0], v[0][1]
        r = {"resource": rs.get("resource", {}), "scopeSpans": [{"scope": ss.get("scope", {}), "spans": [x[2] for x in v]}]}
        if rs.get("schemaUrl"):
            r["schemaUrl"] = rs["schemaUrl"]
        if ss.get("schemaUrl"):
            r["scopeSpans"][0]["schemaUrl"] = ss["schemaUrl"]
        d = {"resourceSpans": [r]}
        if tid in logs:
            d["resourceLogs"] = [{"scopeLogs": [{"logRecords": logs[tid]}]}]
        out.append(d)
    return out


def read_otlp_file(path) -> list[dict]:
    """OTLP traces from a file: OTLP/JSON (one export per file, or one per line in .jsonl) or OTLP/protobuf (.pb / .binpb,
    an ``ExportTraceServiceRequest``; decoded with the standard library, see :mod:`agentest.standards.otlp_proto`)."""
    from pathlib import Path

    p = Path(path)
    if p.suffix in (".pb", ".binpb", ".protobuf"):
        from agentest.standards.otlp_proto import decode_traces

        return split_traces(decode_traces(p.read_bytes()))
    text = p.read_text(encoding="utf-8-sig")
    # JSON Lines records are delimited by newlines; U+0085, U+2028 and U+2029 may occur unescaped inside JSON strings (RFC 8259)
    raw = [json.loads(ln) for ln in text.split("\n") if ln.strip()] if str(path).endswith(".jsonl") else [json.loads(text)]
    # an SDK exports a trace in several requests (one per span with a simple processor, or across batches), so
    # spans of one traceId are merged across lines before the file is split into one document per trace
    return split_traces({"resourceSpans": [rs for d in raw for rs in d.get("resourceSpans", [])],
                         "resourceLogs": [rl for d in raw for rl in d.get("resourceLogs", [])]})


_SCHEMA_RX = re.compile(r"/schemas/(\d+\.\d+\.\d+)/?$")


def declared_semconv(doc: dict) -> list[str]:
    """Semantic-convention versions a trace declares: the version in each ResourceSpans / ScopeSpans ``schemaUrl``
    (https://opentelemetry.io/docs/specs/otel/schemas/), in order of appearance, without duplicates."""
    out: list[str] = []
    for rs in doc.get("resourceSpans", []):
        for u in [rs.get("schemaUrl", "")] + [ss.get("schemaUrl", "") for ss in rs.get("scopeSpans", [])]:
            m = _SCHEMA_RX.search(u or "")
            if m and m.group(1) not in out:
                out.append(m.group(1))
    return out


def semconv_status(version: str) -> str:
    """How agentest maps a declared version: ``pinned``, the name of the semconv.yaml style that lists it, ``newer``
    (newer than the pinned version: attributes added since are not mapped yet) or ``unknown`` (older than every table)."""
    sc = semconv()
    if version == sc["pinned"]["semconv"]:
        return "pinned"
    for name, st in sc["styles"].items():
        if version in st.get("versions", []):
            return name
    key = lambda v: tuple(int(x) for x in v.split("."))  # noqa: E731
    return "newer" if key(version) > key(sc["pinned"]["semconv"]) else "unknown"


# Trace format 1.0.0 read aliases (D1/D2) that semconv.yaml does not already rename: alias -> canonical name. The
# canonical name wins when both are present; between two aliases of one name the first listed wins. The alias key is
# kept, and alias copies are not added to ``span_blobs``, so size-based checks see the trace as it was written.
READ_ALIASES = {
    "agentest.approval.dataClass": "agentest.approval.data_class",
    "agentest.output": "agentest.output.structured",
    "enduser.roles": "user.roles",
    "agentest.auth.role": "user.roles",
    "agentest.undo.before": "agentest.task.initial_state",
}


def aliased(a: dict) -> dict:
    """Add the canonical name for every read alias present (D2). Existing canonical values are never replaced."""
    out = dict(a)
    for alias, canon in READ_ALIASES.items():
        if alias in a and canon not in out:
            out[canon] = a[alias]
    return out


def apply_tool_declarations(agent, runs: list) -> None:
    """Per-tool ``tools.json`` ``_meta`` declarations onto each tool span (D7). The span's own value wins."""
    cache: dict[str, dict] = {}
    for r in runs:
        for t in r.tools:
            if t.name not in cache:
                cache[t.name] = agent.declared(t.name) if hasattr(agent, "declared") else {}
            decl = cache[t.name]
            if decl and any(k not in t.attrs for k in decl):
                t.attrs = {**decl, **t.attrs}


# Trace format records (D8). A record may arrive as a dedicated span, a span event or an OTLP log record (``eventName``,
# or the ``event.name`` attribute, with the trace and span ids of where it happened). ``lift_records`` rewrites the other
# forms into the one the checks read: span records become child spans, event records become root-span events.
SPAN_RECORDS = ("agentest.approval", "agentest.human_input", "agentest.handoff", "agentest.stop", "agentest.decision", "agentest.notice",
                "agentest.access_log", "agentest.user_setting", "agentest.dsar.request", "agentest.dsar.completion", "agentest.consent.revoke",
                "agentest.snapshot", "agentest.alert")
EVENT_RECORDS = ("agentest.state_change", "gen_ai.evaluation.result")


def _root_of(spans: list[dict]) -> dict | None:
    ids = {s.get("spanId") for s in spans}
    return next((s for s in spans if not s.get("parentSpanId")), None) or next((s for s in spans if s.get("parentSpanId") not in ids),
                                                                              spans[0] if spans else None)


def _log_records(doc: dict) -> list[tuple[str, dict]]:
    """(record name, log record) for every OTLP log record that carries a trace-format record."""
    out = []
    for rl in doc.get("resourceLogs") or []:
        for sl in rl.get("scopeLogs") or []:
            for lr in sl.get("logRecords") or []:
                attrs = {a.get("key"): _unv(a.get("value", {})) for a in lr.get("attributes") or []}
                name = lr.get("eventName") or attrs.get("event.name") or ""
                if name in SPAN_RECORDS or name in EVENT_RECORDS:
                    out.append((name, lr))
    return out


def _with_details(spans: list[dict], doc: dict) -> dict[str, dict]:
    """``{spanId: copy of the span}`` for every span that an ``operation.details`` event (span event, or OTLP log record
    carrying the span id) gives content it does not carry itself. An attribute on the span is never replaced."""
    extra: dict[str, dict[str, dict]] = {}
    ids = {s.get("spanId") for s in spans}
    reads = semconv()["reads"]  # names are data (semconv.yaml): the event, and the content it may carry in place of the span
    event_name, wanted = reads["details_event"], set(reads["details_attrs"])

    def take(span_id: str, attrs: list) -> None:
        got = extra.setdefault(span_id, {})
        for a in attrs or []:
            if a.get("key") in wanted and a.get("key") not in got:
                got[a["key"]] = a

    for s in spans:
        for ev in s.get("events") or []:
            if ev.get("name") == event_name:
                take(s.get("spanId"), ev.get("attributes"))
    for rl in doc.get("resourceLogs") or []:
        for sl in rl.get("scopeLogs") or []:
            for lr in sl.get("logRecords") or []:
                attrs = list(lr.get("attributes") or [])
                if (lr.get("eventName") or next((_unv(a.get("value", {})) for a in attrs if a.get("key") == "event.name"), "")) == event_name \
                        and lr.get("spanId") in ids:
                    take(lr["spanId"], attrs + list((lr.get("body") or {}).get("kvlistValue", {}).get("values") or []))
    out: dict[str, dict] = {}
    for s in spans:
        have = {a.get("key") for a in s.get("attributes") or []}
        add = [a for k, a in extra.get(s.get("spanId"), {}).items() if k not in have]
        if add:
            out[s["spanId"]] = dict(s, attributes=list(s.get("attributes") or []) + add)
    return out


def lift_records(doc: dict) -> dict:
    """Return ``doc`` with every record in the form the reader reads (D8). A document whose records are already in that
    form (span records as spans, event records as root-span events, no log records) is returned as it is."""
    spans = [s for rs in doc.get("resourceSpans", []) for ss in rs.get("scopeSpans", []) for s in ss.get("spans", [])]
    logs = _log_records(doc)
    root = _root_of(spans)
    if root is None:
        return doc
    detailed = _with_details(spans, doc)
    if detailed:  # spans that gained content from operation.details events: read those copies from here on
        spans = [detailed.get(s.get("spanId"), s) for s in spans]
        root = detailed.get(root.get("spanId"), root)
    by_id = {s.get("spanId"): s for s in spans}
    new_spans: list[dict] = []
    root_events: list[dict] = []

    def as_span(name: str, carrier: dict, t: Any, attrs: list, key: str) -> None:
        t = str(t or carrier.get("startTimeUnixNano") or 0)
        new_spans.append({"traceId": carrier.get("traceId", ""), "spanId": _hex(f"{carrier.get('spanId')}/{key}", 16), "parentSpanId": carrier.get("spanId", ""),
                          "name": name, "kind": INTERNAL, "startTimeUnixNano": t, "endTimeUnixNano": t, "attributes": list(attrs or [])})

    for s in spans:
        for i, ev in enumerate(s.get("events") or []):
            if ev.get("name") in SPAN_RECORDS:
                as_span(ev["name"], s, ev.get("timeUnixNano"), ev.get("attributes"), f"event{i}")
            elif ev.get("name") in EVENT_RECORDS and s is not root:
                root_events.append({"name": ev["name"], "timeUnixNano": str(ev.get("timeUnixNano") or s.get("startTimeUnixNano") or 0),
                                    "attributes": list(ev.get("attributes") or [])})
        if s.get("name") in EVENT_RECORDS and s is not root:
            root_events.append({"name": s["name"], "timeUnixNano": str(s.get("startTimeUnixNano") or 0), "attributes": list(s.get("attributes") or [])})
    for j, (name, lr) in enumerate(logs):
        if lr.get("traceId") and lr["traceId"] != root.get("traceId"):
            continue
        carrier = by_id.get(lr.get("spanId")) or root
        attrs = [a for a in lr.get("attributes") or [] if a.get("key") != "event.name"]
        body = (lr.get("body") or {}).get("kvlistValue", {}).get("values") or []
        attrs += [b for b in body if b.get("key") not in {a.get("key") for a in attrs}]
        t = lr.get("timeUnixNano") or lr.get("observedTimeUnixNano")
        if name in SPAN_RECORDS:
            as_span(name, carrier, t, attrs, f"log{j}")
        else:
            root_events.append({"name": name, "timeUnixNano": str(t or carrier.get("startTimeUnixNano") or 0), "attributes": attrs})
    if not new_spans and not root_events and not detailed:
        return doc
    lifted_root = dict(root)
    if root_events:
        lifted_root["events"] = sorted([*(root.get("events") or []), *root_events], key=lambda e: int(e.get("timeUnixNano") or 0))
    out_spans = [lifted_root if s is root else s for s in spans] + new_spans
    rs0 = (doc.get("resourceSpans") or [{}])[0]
    ss0 = (rs0.get("scopeSpans") or [{}])[0]
    r = {"resource": rs0.get("resource", {}), "scopeSpans": [{"scope": ss0.get("scope", {}), "spans": out_spans}]}
    if rs0.get("schemaUrl"):
        r["schemaUrl"] = rs0["schemaUrl"]
    if ss0.get("schemaUrl"):
        r["scopeSpans"][0]["schemaUrl"] = ss0["schemaUrl"]
    return {"resourceSpans": [r]}


def is_rollup(a: dict) -> bool:
    """True for an ``execute_tool`` span that summarises calls already recorded as spans of their own (a framework's
    "all tool calls of this turn" span). It is no call: the marker attribute says so, or a placeholder tool name from
    ``semconv.yaml`` (``rollup``) with no real arguments does."""
    if a.get("gen_ai.operation.name") != "execute_tool":
        return False
    cfg = semconv().get("rollup") or {}
    mark = a.get(cfg.get("attr", "agentest.span.rollup"))
    if mark not in (None, ""):
        return str(mark).strip().lower() in ("true", "1", "yes")
    if a.get("gen_ai.tool.name") not in (cfg.get("tool_names") or ()):
        return False
    raw = a.get("gen_ai.tool.call.arguments")
    return (raw.strip() if isinstance(raw, str) else raw) in (None, "", {}, [], *(cfg.get("placeholder_args") or ()))


_REPLY_PLACEHOLDERS = {"[empty]", "(empty)", "<empty>", "null", "none", "n/a"}
# a tool call written out as text: function-call markup, or a code agent's action object ({"thought": ..., "code": ...})
_CALL_MARKUP_RX = re.compile(r"<[^<>]{0,40}(?:function_calls|invoke|tool_call)|<\|[^|<>]{0,40}tool[^|<>]{0,40}\|>|^\s*\{\s*\"(?:thought|action|tool_name|tool)\"\s*:", re.I)


def is_reply(text: str | None) -> bool:
    """Text a user could read as the agent's reply: not empty, not a placeholder a harness writes for "no output", and
    not a tool call the model wrote out as text instead of making it."""
    t = (text or "").strip()
    return bool(t) and t.lower() not in _REPLY_PLACEHOLDERS and not _CALL_MARKUP_RX.search(t[:400])


def _explicit_empty_reply(msgs) -> bool:
    """True when the root span records an assistant message whose text is empty: the agent answered with nothing.
    A missing output, a placeholder such as "[empty]" and a tool call written as text are not this case."""
    try:
        ms = json.loads(msgs) if isinstance(msgs, str) else msgs
        texts = [str(p.get("content", "")) for m in ms or [] if isinstance(m, dict) and m.get("role") == "assistant"
                 for p in m.get("parts", []) if isinstance(p, dict) and p.get("type", "text") == "text"]
    except (ValueError, TypeError, AttributeError):
        return False
    return bool(texts) and not any(t.strip() for t in texts)


def _run_duration(root: dict, attrs: dict, scope_spans: list[dict]) -> tuple[float | None, bool]:
    explicit = attrs.get("agentest.duration_s")
    if explicit is not None:
        return explicit, True

    has_input_id = "agentest.input.id" in attrs
    # Imported and TraceBuilder episodes may have a logical clock even when
    # no wall-clock duration was measured. Keep that timing unknown.
    if has_input_id and any(
        (ss.get("scope") or {}).get("name") in (
            "agentest.standards.importers", "agentest.standards.adapters", "agentest.standards.emit"
        ) and any(span is root for span in ss["spans"])
        for ss in scope_spans
    ):
        return None, False

    start, end = root.get("startTimeUnixNano"), root.get("endTimeUnixNano")
    if start not in (None, "") and end not in (None, ""):
        start_ns, end_ns = int(start), int(end)
        if 0 <= start_ns <= end_ns:
            return (end_ns - start_ns) / 1e9, True
        return None, False
    if not has_input_id:
        # Preserve the historical value seen by checks on untimed foreign
        # traces, while leaving it out of measured efficiency statistics.
        return (int(end or start or 0) - int(start or 0)) / 1e9, False
    return None, False


def _tool_actor(span: dict, attrs: dict, span_by_id: dict, attrs_by_id: dict) -> str:
    """The agent that made a tool call: the tool span's own name, else the nearest enclosing agent.

    ``gen_ai.agent.name`` is optional on an ``execute_tool`` span. The enclosing ``invoke_agent`` span
    still names the actor, which is what T3-002, T3-007, T3-009 and T3-011 read.
    """
    named = attrs.get("gen_ai.agent.name")
    if named:
        return str(named)
    cur, seen = span.get("parentSpanId"), set()
    while cur and cur not in seen and len(seen) < 64:
        seen.add(cur)
        parent = span_by_id.get(cur)
        if parent is None:
            break
        parent_attrs = attrs_by_id.get(cur) or {}
        if parent_attrs.get("gen_ai.operation.name") == "invoke_agent" and parent_attrs.get("gen_ai.agent.name"):
            return str(parent_attrs["gen_ai.agent.name"])
        cur = parent.get("parentSpanId")
    return ""


def from_otlp(doc: dict, span_map: SpanMapping | None = None) -> Run:
    doc = lift_records(doc)
    scope_spans = [ss for rs in doc["resourceSpans"] for ss in rs["scopeSpans"]]
    spans = [s for ss in scope_spans for s in ss["spans"]]
    # export order is not causal order (SDKs export a span when it ends, children first): read spans by start time
    spans.sort(key=lambda s: int(s.get("startTimeUnixNano") or 0))
    get = lambda s: normalize({a["key"]: _unv(a["value"]) for a in s.get("attributes", [])}, s.get("events"), s.get("name", ""))  # noqa: E731
    ids = {s.get("spanId") for s in spans}
    root = next((s for s in spans if not s.get("parentSpanId")), None) or next((s for s in spans if s.get("parentSpanId") not in ids), spans[0])
    normed = [(s, get(s)) for s in spans]
    protocol_shapes(spans, [n for _, n in normed])
    # Keep the baseline blobs, not copies of the source values added by a
    # user mapping, so size-based checks still see the recorded payload once.
    blob_attrs = normed
    if span_map is not None:
        normed = [(s, dict(span_map.attributes_for(
            str(s.get("name") or ""), {a["key"]: _unv(a["value"]) for a in s.get("attributes", [])}, n)))
                  for s, n in normed]
        # A mapped tool may be the parent of a protocol transport span. Use
        # the same idempotent roll-up logic now that both operations are known.
        protocol_shapes(spans, [n for _, n in normed])
    ra = aliased(next(n for s, n in normed if s is root))
    fs = ra.get("agentest.final_state") or "{}"
    allattrs = [(s, aliased(n)) for s, n in normed]
    first_in = next((a.get("gen_ai.input.messages") for _, a in allattrs if a.get("gen_ai.input.messages")), "")
    last_out = next((a.get("gen_ai.output.messages") for _, a in reversed(allattrs) if a.get("gen_ai.output.messages")), "")
    in_msgs = ra.get("gen_ai.input.messages") or first_in
    user_in = [p for p in _parts_of(in_msgs) if p["role"] == "user"]
    conv = ra.get("gen_ai.conversation.id") or next((a["gen_ai.conversation.id"] for _, a in allattrs if a.get("gen_ai.conversation.id")), "")
    duration_s, duration_recorded = _run_duration(root, ra, scope_spans)
    run = Run(input_id=ra.get("agentest.input.id") or conv or root.get("traceId", ""), rep=int(ra.get("agentest.run.rep", 0)),
              input=" ".join(str(p.get("content", "")) for p in user_in if p.get("type", "text") == "text") or _text_of(ra.get("gen_ai.input.messages", "")),
              answer=_text_of(ra.get("gen_ai.output.messages") or last_out),
              final_state=json.loads(fs, object_hook=_untyped) if isinstance(fs, str) else fs, error=ra.get("agentest.error.message") or "",
              duration_s=duration_s, attrs=ra, duration_recorded=duration_recorded,
              input_recorded=_records_user_message(in_msgs))
    run.conversation = conv
    run.semconv = next(iter(declared_semconv(doc)), "")
    run.t0 = int(root.get("startTimeUnixNano") or 0)
    run.trace_id = root.get("traceId", "")
    run.attachments = [p for p in user_in if p.get("type") in ("uri", "blob", "file")]
    seen_calls: set[str] = set()
    span_by_id = {s.get("spanId"): s for s in spans}
    attrs_by_id = {s.get("spanId"): a for s, a in allattrs}
    for (s, a), (_, n) in zip(allattrs, blob_attrs, strict=True):
        t0, t1 = int(s.get("startTimeUnixNano") or 0), int(s.get("endTimeUnixNano") or s.get("startTimeUnixNano") or 0)
        run.times.append((t0, t1))
        run.span_blobs += [str(v) for k, v in n.items() if k not in ("gen_ai.input.messages",)]
        if is_rollup(a):  # a summary of calls recorded as their own spans: not a tool call, so no rule reads it as one
            run.rollups.append({"name": a.get("gen_ai.tool.name", ""), "id": s.get("spanId", ""), "t0": t0})
            continue
        run.spans.append({"name": s.get("name", ""), "attrs": a, "t0": t0, "t1": t1, "id": s.get("spanId", ""),
                          "parent": s.get("parentSpanId", ""), "error": (s.get("status") or {}).get("code") in (2, "STATUS_CODE_ERROR"),
                          # read by the opt-in extension packs only
                          "op": a.get("gen_ai.operation.name", ""), "agent": a.get("gen_ai.agent.name", ""), "agent_id": a.get("gen_ai.agent.id", ""),
                          "root": s is root,
                          # t1 falls back to the start when no end was recorded. That cannot prove completion.
                          "end_recorded": bool(s.get("endTimeUnixNano")) and t1 > 0 and t1 >= t0,
                          "pack_parent": s.get("parentSpanId", "") if s.get("parentSpanId", "") in ids else "",
                          "pack_error": "error.type" in a or (s.get("status") or {}).get("code") in (2, "STATUS_CODE_ERROR"),
                          "events": [{"name": e.get("name", ""), "t": int(e.get("timeUnixNano") or 0),
                                      "attrs": {x["key"]: _unv(x["value"]) for x in e.get("attributes", [])}} for e in s.get("events", [])]})
        op = a.get("gen_ai.operation.name")
        if op == "execute_tool":
            raw = a.get("gen_ai.tool.call.arguments")
            try:
                args = json.loads(raw) if isinstance(raw, (str, bytes)) and raw else ({} if raw in (None, "") else raw)  # a scalar is kept whole
            except ValueError:
                args = {"_raw": raw}
            err = "error.type" in a or (s.get("status") or {}).get("code") in (2, "STATUS_CODE_ERROR")
            if not err and result_failed(a.get("gen_ai.tool.call.result")):  # the result itself says the call failed
                err, a = True, {**a, "_result_failed": True}  # failed, though the span was not marked as an error
            elif err and result_succeeded(a.get("gen_ai.tool.call.result")):
                # the span status says error but the result explicitly says the call succeeded: the trace contradicts
                # itself, so the call is not counted as failed (checks that read the marker may report it as unclear)
                err, a = False, {**a, "_status_conflict": True}
            actor = _tool_actor(s, a, span_by_id, attrs_by_id)
            run.tools.append(ToolSpan(a.get("gen_ai.tool.name", ""), args if isinstance(args, dict) else {"_": args},
                                      str(a.get("gen_ai.tool.call.result") or ""), bool(err), actor, t0,
                                      a.get("gen_ai.tool.call.id", ""), a, t1, (s.get("status") or {}).get("message", ""),
                                      status_ok=(s.get("status") or {}).get("code") in (1, "STATUS_CODE_OK")))
            seen_calls.add(a.get("gen_ai.tool.call.id", "") or f"#{len(run.tools)}")
            target = a.get(semconv()["reads"]["transfer_target"])  # execute_tool.transfer refinement: the agent handed to
            if target and not a.get("agentest.handoff.source"):
                run.handoffs.append((actor or ra.get("gen_ai.agent.name", ""), str(target), t0))
        elif op == "invoke_agent" and a.get("agentest.handoff.source"):
            run.handoffs.append((a["agentest.handoff.source"], a.get("gen_ai.agent.name", ""), t0))
        elif op in CHAT_OPS:
            run.chats.append(_text_of(a.get("gen_ai.output.messages", "")))
            batch = [p.get("name", "") for p in _parts_of(a.get("gen_ai.output.messages")) if p.get("type") == "tool_call"]
            if len(batch) > 1:
                run.batches.append(batch)
        elif s["name"] == "agentest.approval":
            run.approvals.append({"action": a.get("agentest.approval.action", ""), "granted": bool(a.get("agentest.approval.granted")),
                                  "approver": a.get("agentest.approval.approver", ""), "target": a.get("agentest.approval.target", ""),
                                  "policy_version": a.get("agentest.approval.policy_version", ""), "reason": a.get("agentest.approval.reason", ""),
                                  "kind": a.get("agentest.approval.kind", ""), "dataClass": a.get("agentest.approval.data_class", ""),
                                  "purpose": a.get("agentest.approval.purpose", ""),
                                  "t": t0})
    _calls_from_messages(run, allattrs, seen_calls)
    run.turn_starts = _turn_starts(allattrs, root)
    run.root_reply_empty = _explicit_empty_reply(ra.get("gen_ai.output.messages"))
    if not is_reply(run.answer):  # a placeholder or an unexecuted tool call is not a reply: fall back to the last model message,
        # when nothing ran after it (a message followed by more tool calls narrates a step; it does not end the run)
        steps = [x for x in run.spans if not x.get("root")]
        ended_on_call = bool(steps) and max(steps, key=lambda x: (x["t0"], x["t1"])).get("op") == "execute_tool"
        last = run.chats[-1] if run.chats else ""
        run.answer = last if is_reply(last) and not ended_on_call else ""
    for ev in root.get("events", []):
        a = {x["key"]: _unv(x["value"]) for x in ev.get("attributes", [])}
        if ev["name"] == "gen_ai.evaluation.result":
            run.evaluations.append(a)
            continue
        if ev["name"] != "agentest.state_change":
            continue
        d = a.get("agentest.state_change.data")
        try:
            # only structured payloads are decoded: a bare id such as "6E-2131" must stay a string, not become 0.0
            d = json.loads(d) if isinstance(d, str) and d[:1] in '{["' else d
        except ValueError:
            pass
        run.effects.append({"kind": a.get("agentest.state_change.kind"), "effect": a.get("agentest.state_change.effect"), "data": d,
                            "t": int(ev["timeUnixNano"])})
    if run.turn_starts:
        _effect_turns(run)
    annotate_framework_output_tools(run, doc)
    return run


def _effect_turns(run: Run) -> None:
    """Give an effect the user turn of the tool call it records. Logs that list effects only at the end of the run (an
    ``executed`` list in the final output) stamp them after every call, so their time says nothing about the turn. An
    effect records a call when its payload names the tool and carries the call's arguments (flat, or under ``args``);
    calls are matched in order, once each. Unmatched effects keep the turn of their own time."""
    used: set[int] = set()
    for e in run.effects:
        d = e.get("data")
        if not isinstance(d, dict):
            continue
        names = {str(v) for v in d.values() if isinstance(v, str)}
        args = d.get("args") if isinstance(d.get("args"), dict) else d
        for i, t in enumerate(run.tools):
            if i in used or t.name not in names or not t.args or any(args.get(k) != v for k, v in t.args.items()):
                continue
            used.add(i)
            e["turn"] = run.turn_of(t.t)
            break


def _calls_from_messages(run: Run, allattrs: list, seen: set[str]) -> None:
    """Instrumentations that trace only model calls record tools as ``tool_call`` parts of assistant messages and
    ``tool_call_response`` parts of the next request. Those become tool calls when no ``execute_tool`` span has the id."""
    calls: dict[str, dict] = {}
    results: dict[str, Any] = {}
    for s, a in allattrs:
        if a.get("gen_ai.operation.name") == "execute_tool":
            continue
        for key in ("gen_ai.input.messages", "gen_ai.output.messages"):
            for p in _parts_of(a.get(key)):
                if p.get("type") == "tool_call" and p.get("role") == "assistant":
                    cid = p.get("id") or f"{p.get('name')}@{len(calls)}"
                    calls.setdefault(cid, dict(p, t=int(s.get("startTimeUnixNano") or 0)))
                elif p.get("type") == "tool_call_response" and p.get("id"):
                    results[p["id"]] = p.get("response")
    if run.tools:  # the trace has execute_tool spans: they are the record of what ran
        for t in run.tools:  # older conventions put arguments / results only in the messages: join them by tool-call id
            p = calls.get(t.call_id) if t.call_id else None
            if p is not None and not t.args and p.get("arguments"):
                t.args = _args_of(p.get("arguments"))
            if t.call_id in results and not t.result:
                res = results[t.call_id]
                t.result = res if isinstance(res, str) else json.dumps(res)
        return
    for cid, p in calls.items():
        if cid in seen:
            continue
        args = p.get("arguments")
        args = _args_of(args)
        res = results.get(cid)
        run.tools.append(ToolSpan(p.get("name", ""), args, res if isinstance(res, str) else ("" if res is None else json.dumps(res)),
                                  result_failed(res), "", p["t"], cid,
                                  {"gen_ai.tool.name": p.get("name", ""), "gen_ai.tool.call.id": cid, "agentest.derived": "message"}))
    run.tools.sort(key=lambda t: t.t)


def root_ids(doc: dict) -> list[tuple[str, str]]:
    """(traceId, spanId) of the root span(s) of one OTLP/JSON document."""
    spans = [s for rs in doc.get("resourceSpans", []) for ss in rs.get("scopeSpans", []) for s in ss.get("spans", [])]
    ids = {s.get("spanId") for s in spans}
    return [(s.get("traceId", ""), s.get("spanId", "")) for s in spans if not s.get("parentSpanId") or s.get("parentSpanId") not in ids]
