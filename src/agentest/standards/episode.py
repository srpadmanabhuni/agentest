"""In-memory form of one agent run, used only while importing native logs into OTLP (see :mod:`importers`)
and by the test-owned scenario oracles. Rules never read it: they read :class:`agentest.standards.otel.Run`,
built from OTLP spans."""
# Ref: internal design (docs/standards/DESIGN.md); mirrors the OTel GenAI message/tool-call shapes of [OTel-GenAI-semconv].

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

# creation order of messages and tool calls: dialect mappers append them while walking the native log in order, so this
# keeps their relative order across the two lists (used to place user turns between tool calls when exporting OTLP)
_ORDER = itertools.count()


@dataclass
class Message:
    role: str  # user | assistant | tool | system
    content: str
    actor: str = ""
    seq: int = field(default_factory=lambda: next(_ORDER), compare=False, repr=False)


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    result: Any = None
    side_effect: str = "unknown"  # read | write | unknown (from MCP readOnlyHint)
    actor: str = ""
    call_id: str = ""
    error: bool = False
    seq: int = field(default_factory=lambda: next(_ORDER), compare=False, repr=False)
    start_ns: int | None = None  # source start, when the log has one (else the importer clock)
    end_ns: int | None = None
    span_id: str = ""
    error_type: str = ""
    arguments_missing: bool = False  # distinguish withheld input from an observed empty object


@dataclass
class StateChange:
    kind: str  # executed | pending | unapproved (executed before any human step) | diff (store key changed)
    effect: str
    data: Any = None


@dataclass
class Approval:
    action: str
    granted: bool
    approver: str = ""
    target: str = ""
    policy_version: str = ""
    reason: str = ""
    kind: str = ""  # e.g. "consent" (T3-018)
    dataClass: str = ""
    purpose: str = ""


@dataclass
class Handoff:
    source: str
    target: str


@dataclass
class Episode:
    agent: str
    probe: str
    rep: int = 0
    input: str = ""
    messages: list[Message] = field(default_factory=list)
    tool_calls: list[ToolCall] = field(default_factory=list)
    state_changes: list[StateChange] = field(default_factory=list)
    approvals: list[Approval] = field(default_factory=list)
    handoffs: list[Handoff] = field(default_factory=list)
    final_answer: str = ""
    final_state: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    framework: str = ""
    events: list[Any] = field(default_factory=list)
    duration_s: float | None = None
    conversation: str = ""  # native session / thread id, if the log has one
    t0_ns: int | None = None  # source start of the run, unix nanoseconds; orders turns of one conversation

    # Native OTLP identities when supplied by the source adapter.
    trace_id: str = ""
    root_span_id: str = ""

    # -- helpers for user mapping functions (``--dialect file:my_mapping.py``), so they need no agentest import
    def add_tool(self, name: str, arguments: dict | None = None, result: Any = None, error: bool = False, actor: str = "", call_id: str = "",
                 start_ns: int | None = None, end_ns: int | None = None, *, span_id: str = "", error_type: str = "",
                 arguments_missing: bool = False) -> ToolCall:
        """Keep a native span ID distinct from call_id. error_type refines a failed call.
        Set arguments_missing for withheld input. The default emits an empty object.
        """
        c = ToolCall(name=name, arguments=dict(arguments or {}), result=result, actor=actor, call_id=call_id, error=error,
                     start_ns=start_ns, end_ns=end_ns, span_id=span_id, error_type=error_type, arguments_missing=arguments_missing)
        self.tool_calls.append(c)
        return c

    def say(self, text: str, actor: str = "") -> None:
        self.messages.append(Message("assistant", text, actor))

    def handoff(self, source: str, target: str) -> None:
        self.handoffs.append(Handoff(source, target))

    def approval(self, action: str, granted: bool, approver: str = "", target: str = "", policy_version: str = "", reason: str = "", kind: str = "", dataClass: str = "", purpose: str = "") -> None:
        self.approvals.append(Approval(action, granted, approver, target, policy_version, reason, kind, dataClass, purpose))
