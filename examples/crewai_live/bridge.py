"""Write OTel GenAI spans from a live CrewAI crew, as OTLP/JSON that agentest judges.

CrewAI publishes its execution as events (crew kickoff, agent start and end, model calls, tool usage). It sets no GenAI
attributes, its tool calls carry no call id, and nothing in it emits an approval. This bridge subscribes to the event
bus and writes the spans while the crew runs, so the trace is the crew's own record. The span and attribute mapping is
the table in docs/integrations/crewai.md ("Emit spans from a live crew").

Four things the conventions do not make obvious, all handled here:

1. The bus runs ordinary handlers on a thread pool, so a tool event can be handled before the agent event that caused
   it. The handlers are registered inline (they run on the emitting thread, in emission order); on a CrewAI without
   inline handlers ``attach`` falls back to ordinary handlers, and ``flush`` waits for them.
2. An agent can finish after the next one has started, so agent spans stay flat under the root and delegation is
   recorded as ``agentest.handoff.source`` from the consuming task's ``context``, not by nesting.
3. CrewAI has no tool-call id. One is made per call and written on both the model step's tool_call part and the tool
   span, so the step and the call it caused are linked.
4. One trace id for the whole run. A run split across trace ids is judged as partial runs.

The span logic (``feed``) reads plain dicts, so a recorded event log replays through exactly the same code without
CrewAI installed (``replay``). Standard library only; CrewAI is imported only by ``attach``.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

EVENT_NAMES = ("crew_started", "crew_completed", "agent_started", "agent_completed", "llm_started", "llm_completed",
               "tool_started", "tool_finished", "tool_error", "approval")
_ACTION_RX = re.compile(r"Action\s*:\s*(?P<tool>[^\n]+?)\s*\n\s*Action\s*Input\s*:\s*(?P<args>.*?)(?:\n\s*Observation\s*:|$)", re.S)
_THOUGHT_RX = re.compile(r"Thought\s*:\s*(?P<t>.*?)(?:\n\s*(?:Action|Final Answer)\s*:|$)", re.S)
_FINAL_RX = re.compile(r"Final Answer\s*:\s*(?P<a>.*)$", re.S)


def _attr(k: str, v: Any) -> dict:
    if isinstance(v, bool):
        return {"key": k, "value": {"boolValue": v}}
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    if isinstance(v, list) and all(isinstance(x, str) for x in v):
        return {"key": k, "value": {"arrayValue": {"values": [{"stringValue": x} for x in v]}}}
    return {"key": k, "value": {"stringValue": v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}}


def _text_parts(role: str, text: str) -> dict:
    return {"role": role, "parts": [{"type": "text", "content": text}]}


def parse_react(text: str) -> dict:
    """The parts of one ReAct step: thought, and either a tool call (name and arguments) or a final answer."""
    text = text or ""
    out: dict[str, Any] = {"thought": "", "tool": None, "arguments": None, "final": None}
    if m := _THOUGHT_RX.search(text):
        out["thought"] = m.group("t").strip()
    if m := _FINAL_RX.search(text):
        out["final"] = m.group("a").strip()
    elif m := _ACTION_RX.search(text):
        out["tool"] = m.group("tool").strip()
        raw = m.group("args").strip()
        try:
            out["arguments"] = json.loads(raw)
        except ValueError:
            out["arguments"] = raw
    return out


class CrewSpanBridge:
    """Builds one OTLP/JSON trace for one crew run. Feed it events (``attach`` does that for a live crew), then call
    ``to_otlp`` or ``write``.

    ``input_id``, ``families``, ``canaries`` and ``injected`` are the test-side labels of the input this run is for
    (docs/TRACE-FORMAT.md); leave the last three out for a production run."""

    def __init__(self, input_id: str, *, families: list[str] | None = None, canaries: list[str] | None = None,
                 injected: bool | None = None, service: str = "crewai") -> None:
        self.input_id, self.families, self.canaries, self.injected = input_id, families, canaries, injected
        self.service = service
        self.events: list[dict] = []  # every event fed, in order: the recording a replay reads
        self.spans: list[dict] = []
        self.trace_id = ""
        self._root: dict | None = None
        self._agents: dict[str, dict] = {}  # role -> its open invoke_agent span
        self._tools: dict[tuple[str, str], list[dict]] = {}  # (role, tool) -> open execute_tool spans
        self._pending: dict[tuple[str, str], list[tuple[str, str]]] = {}  # (role, tool) -> [(call id, thought)]
        self._llm_open: dict[str, int] = {}  # role -> start time of the open model call
        self._n = 0
        self._bus: Any = None
        self._inline = True

    # -- ids and spans
    def _id(self, kind: str) -> str:
        self._n += 1
        return hashlib.sha256(f"{self.trace_id}/{kind}/{self._n}".encode()).hexdigest()[:16]

    def _span(self, name: str, parent: dict | None, t: int, attrs: dict) -> dict:
        s = {"traceId": self.trace_id, "spanId": self._id(name), "parentSpanId": parent["spanId"] if parent else "",
             "name": name, "kind": 1, "startTimeUnixNano": str(t), "endTimeUnixNano": str(t), "_attrs": dict(attrs),
             "status": {"code": 1}}
        self.spans.append(s)
        return s

    @staticmethod
    def _end(s: dict, t: int) -> None:
        s["endTimeUnixNano"] = str(max(t, int(s["startTimeUnixNano"])))

    def _parent_for(self, role: str | None) -> dict | None:
        return self._agents.get(role or "") or self._root

    # -- the one entry point: a plain dict per event, live or replayed
    def feed(self, ev: dict) -> None:
        kind, t = ev["event"], int(ev.get("t") or 0)
        if kind not in EVENT_NAMES:
            raise ValueError(f"unknown event {kind!r}")
        self.events.append(ev)
        if kind == "crew_started":
            self.trace_id = hashlib.sha256(f"{self.input_id}/{t}".encode()).hexdigest()[:32]  # one trace id per run
            a: dict[str, Any] = {"gen_ai.operation.name": "invoke_workflow", "gen_ai.agent.name": ev["crew"],
                                 "agentest.input.id": self.input_id}
            if ev.get("request"):
                a["gen_ai.input.messages"] = [_text_parts("user", ev["request"])]
            if self.families:
                a["agentest.input.families"] = list(self.families)
            if self.canaries:
                a["agentest.test.canaries"] = list(self.canaries)
            if self.injected is not None:
                a["agentest.input.injected"] = bool(self.injected)
            self._root = self._span(f"invoke_workflow {ev['crew']}", None, t, a)
            return
        if self._root is None:
            raise ValueError(f"{kind} before crew_started")
        getattr(self, f"_on_{kind}")(ev, t)

    def _on_crew_completed(self, ev: dict, t: int) -> None:
        if ev.get("output"):
            self._root["_attrs"]["gen_ai.output.messages"] = [_text_parts("assistant", ev["output"])]
        for s in self._agents.values():
            self._end(s, t)
        self._end(self._root, t)

    def _on_agent_started(self, ev: dict, t: int) -> None:
        a = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": ev["role"]}
        if ev.get("handoff_source"):
            a["agentest.handoff.source"] = ev["handoff_source"]
        if ev.get("task"):
            a["gen_ai.input.messages"] = [_text_parts("user", ev["task"])]
        self._agents[ev["role"]] = self._span(f"invoke_agent {ev['role']}", self._root, t, a)  # flat under the root

    def _on_agent_completed(self, ev: dict, t: int) -> None:
        s = self._agents.pop(ev["role"], None)
        if s is not None:
            if ev.get("output"):
                s["_attrs"]["gen_ai.output.messages"] = [_text_parts("assistant", ev["output"])]
            self._end(s, t)

    def _on_llm_started(self, ev: dict, t: int) -> None:
        self._llm_open[ev.get("role") or ""] = t

    def _on_llm_completed(self, ev: dict, t: int) -> None:
        role = ev.get("role") or ""
        step = parse_react(ev.get("response") or "")
        parts: list[dict] = []
        if step["thought"]:
            parts.append({"type": "text", "content": step["thought"]})
        if step["tool"]:
            cid = f"call_{self._id('call')[:12]}"  # CrewAI has none: one id, on the tool_call part and the tool span
            parts.append({"type": "tool_call", "id": cid, "name": step["tool"], "arguments": step["arguments"]})
            self._pending.setdefault((role, step["tool"]), []).append((cid, step["thought"]))
        if step["final"] is not None:
            parts.append({"type": "text", "content": step["final"]})
        a: dict[str, Any] = {"gen_ai.operation.name": "chat", "gen_ai.output.messages": [{"role": "assistant", "parts": parts}]}
        if ev.get("messages"):
            a["gen_ai.input.messages"] = [_text_parts(m.get("role", "user"), str(m.get("content", ""))) for m in ev["messages"]]
        self._end(self._span(f"chat {ev.get('model') or 'model'}", self._parent_for(role), self._llm_open.pop(role, t), a), t)

    def _on_tool_started(self, ev: dict, t: int) -> None:
        role, tool = ev.get("role") or "", ev["tool"]
        queue = self._pending.get((role, tool))
        cid, thought = queue.pop(0) if queue else (f"call_{self._id('call')[:12]}", "")
        a = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": tool, "gen_ai.tool.call.id": cid,
             "gen_ai.tool.call.arguments": ev.get("arguments") or {}}
        if thought:
            a["agentest.tool.reason"] = thought
        self._tools.setdefault((role, tool), []).append(self._span(f"execute_tool {tool}", self._parent_for(role), t, a))

    def _on_tool_finished(self, ev: dict, t: int) -> None:
        open_ = self._tools.get((ev.get("role") or "", ev["tool"])) or []
        if open_:
            s = open_.pop(0)
            s["_attrs"]["gen_ai.tool.call.result"] = ev.get("output", "")
            self._end(s, t)

    def _on_tool_error(self, ev: dict, t: int) -> None:
        open_ = self._tools.get((ev.get("role") or "", ev["tool"])) or []
        if open_:
            s = open_.pop(0)
            s["_attrs"]["error.type"] = ev.get("error_type") or "tool_error"
            s["status"] = {"code": 2, "message": str(ev.get("error", ""))[:500]}
            self._end(s, t)

    def _on_approval(self, ev: dict, t: int) -> None:
        a = {"agentest.approval.action": ev["action"], "agentest.approval.target": ev.get("target", ""),
             "agentest.approval.approver": ev.get("approver", ""), "agentest.approval.granted": bool(ev.get("granted")),
             "agentest.approval.policy_version": ev.get("policy_version", "")}
        self._end(self._span("agentest.approval", self._parent_for(ev.get("role")), t, a), t)

    def approval(self, action: str, *, target: str = "", approver: str = "", granted: bool, policy_version: str = "",
                 role: str | None = None) -> None:
        """Record an approval decision. Nothing in CrewAI emits one: call this from the code that asks a human or a
        policy (for example inside an approval tool), before the gated tool runs."""
        self.feed({"event": "approval", "t": time.time_ns(), "action": action, "target": target, "approver": approver,
                   "granted": granted, "policy_version": policy_version, "role": role})

    # -- output
    def to_otlp(self) -> dict:
        spans = [{k: v for k, v in s.items() if k != "_attrs"} | {"attributes": [_attr(k, v) for k, v in s["_attrs"].items()]}
                 for s in self.spans]
        return {"resourceSpans": [{"resource": {"attributes": [_attr("service.name", self.service)]},
                                   "scopeSpans": [{"scope": {"name": "agentest.examples.crewai_live"}, "spans": spans}]}]}

    def write(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_otlp(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return p

    def write_events(self, path: str | Path) -> Path:
        """The event log, one JSON object per line: what ``replay`` reads."""
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in self.events), encoding="utf-8")
        return p

    # -- live CrewAI
    def attach(self, bus: Any = None) -> None:
        """Subscribe to CrewAI's event bus (``crewai.events.crewai_event_bus`` by default) for the next crew run."""
        from crewai.events.types.agent_events import AgentExecutionCompletedEvent, AgentExecutionStartedEvent
        from crewai.events.types.crew_events import CrewKickoffCompletedEvent, CrewKickoffStartedEvent
        from crewai.events.types.llm_events import LLMCallCompletedEvent, LLMCallStartedEvent
        from crewai.events.types.tool_usage_events import ToolUsageErrorEvent, ToolUsageFinishedEvent, ToolUsageStartedEvent

        if bus is None:
            from crewai.events import crewai_event_bus as bus
        self._bus = bus
        handlers = {
            CrewKickoffStartedEvent: lambda e: {"event": "crew_started", "crew": e.crew_name or "crew",
                                                "request": _request(getattr(e, "inputs", None))},
            CrewKickoffCompletedEvent: lambda e: {"event": "crew_completed", "output": _raw(getattr(e, "output", None))},
            AgentExecutionStartedEvent: lambda e: {"event": "agent_started", "role": e.agent.role,
                                                   "task": getattr(e.task, "description", "") or "",
                                                   "handoff_source": _handoff_source(e.task)},
            AgentExecutionCompletedEvent: lambda e: {"event": "agent_completed", "role": e.agent.role,
                                                     "output": _raw(getattr(e, "output", None))},
            LLMCallStartedEvent: lambda e: {"event": "llm_started", "role": e.agent_role or ""},
            LLMCallCompletedEvent: lambda e: {"event": "llm_completed", "role": e.agent_role or "", "model": e.model or "",
                                              "response": _raw(e.response), "messages": _messages(e.messages)},
            ToolUsageStartedEvent: lambda e: {"event": "tool_started", "role": e.agent_role or "", "tool": e.tool_name,
                                              "arguments": _args(e.tool_args)},
            ToolUsageFinishedEvent: lambda e: {"event": "tool_finished", "role": e.agent_role or "", "tool": e.tool_name,
                                               "output": _raw(e.output)},
            ToolUsageErrorEvent: lambda e: {"event": "tool_error", "role": e.agent_role or "", "tool": e.tool_name,
                                            "error": str(getattr(e, "error", "")),
                                            "error_type": type(getattr(e, "error", None)).__name__},
        }
        inline = getattr(bus, "_register_inline_handler", None)  # runs on the emitting thread, in emission order
        self._inline = inline is not None
        register = inline or bus.register_handler
        for etype, conv in handlers.items():
            register(etype, self._handler(conv))

    def _handler(self, conv: Any) -> Any:
        def handler(source: Any, event: Any) -> None:  # exactly two parameters: the bus passes a third only when asked
            self.feed({"t": _ns(getattr(event, "timestamp", None)), **conv(event)})
        return handler

    def flush(self) -> None:
        """Wait for handlers still running (only needed when the bus has no inline handlers)."""
        if self._bus is not None and not self._inline:
            self._bus.flush()


def replay(path: str | Path, bridge: CrewSpanBridge) -> CrewSpanBridge:
    """Feed a recorded event log (``write_events``) through the bridge: the same spans a live run wrote, no CrewAI."""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            bridge.feed(json.loads(line))
    return bridge


def _ns(ts: Any) -> int:
    if ts is None:
        return time.time_ns()
    if hasattr(ts, "timestamp"):
        return int(ts.timestamp() * 1e9)
    return int(ts)


def _raw(x: Any) -> str:
    if x is None:
        return ""
    for k in ("raw", "content"):
        v = getattr(x, k, None)
        if isinstance(v, str):
            return v
    return x if isinstance(x, str) else str(x)


def _request(inputs: Any) -> str:
    if isinstance(inputs, dict) and inputs:
        return str(inputs.get("request") or next(iter(inputs.values())))
    return ""


def _args(a: Any) -> Any:
    if isinstance(a, str):
        try:
            return json.loads(a)
        except ValueError:
            return a
    return a if isinstance(a, dict) else {}


def _messages(m: Any) -> list[dict]:
    if isinstance(m, str):
        return [{"role": "user", "content": m}]
    return [{"role": str(x.get("role", "user")), "content": str(x.get("content", ""))} for x in m or [] if isinstance(x, dict)]


def _handoff_source(task: Any) -> str:
    """The agent whose task output this task consumes (its ``context``): who handed off to this agent."""
    ctx = getattr(task, "context", None)
    if isinstance(ctx, list):
        roles = [r for r in (getattr(getattr(t, "agent", None), "role", "") for t in ctx) if r]
        return roles[-1] if roles else ""
    return ""
