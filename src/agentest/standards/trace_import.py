"""Import traces exported from Langfuse, LangSmith, Arize Phoenix or any OpenTelemetry collector: ``agentest import``.

Each source is read as its vendor documents its export, and written as OTLP/JSON with the OpenTelemetry GenAI span shapes
agentest already reads (one ``invoke_agent`` root per trace, ``chat`` spans for model calls, ``execute_tool`` spans for tool
calls). The output file is what ``agentest std run --otlp FILE`` judges, so an import and a trace that was emitted as OTel in the
first place go through the same rules. This module only maps shapes. It computes no verdict, calls no model and needs no
network. Nothing outside the standard library is used.

Sources and the export shapes they read:

``langfuse``
    A trace with its ``observations`` (``GET /api/public/traces/{id}``, or one trace taken from the list endpoint's ``data``), a list
    of such traces, ``{"data": [...]}``, a JSON-lines file of them, or a list of observations that carry ``traceId``. A
    ``GENERATION`` is a model call, a ``TOOL`` is a tool call, an ``AGENT`` names the agent that ran its tool calls. An observation of
    another type is a tool call when its name is a tool the model asked for in a generation of the same trace (older SDKs wrote tool
    calls as plain spans). ``level: ERROR`` marks a failed observation.
``langsmith``
    A run (``id``, ``run_type``, ``inputs``, ``outputs``, ``error``, ``parent_run_id``, ``trace_id``, ``child_runs``) or a list of
    runs, flat or as a tree, ``{"runs": [...]}`` or JSON lines. ``run_type: llm`` is a model call, ``tool`` is a tool call.
``phoenix``
    Spans as the Phoenix REST API returns them (``GET /v1/projects/{project}/spans``: ``{"data": [...]}``, or a list, or JSON lines),
    with OpenInference attributes flat or nested. The span attributes are kept as they are; agentest reads the OpenInference
    names through its own mapping table (``semconv.yaml``).
``otel``
    OTLP/JSON (one export, or one export per line), or OTLP/protobuf (``.pb``). It is checked to hold GenAI spans, and written as one
    document.

Not read: Phoenix dataframes, parquet and CSV exports, Langfuse CSV exports, LangSmith runs that hold only S3 URLs for their
inputs and outputs, retriever runs and chain or wrapper observations (they are not tool calls), images and audio.
"""
# Docs used (opened 13 Dec 2026):
#   Langfuse data model (traces, observations, sessions):  https://langfuse.com/docs/observability/data-model
#   Langfuse API types (TraceWithFullDetails, ObservationsView: id, type, name, startTime, endTime, input, output, level, statusMessage,
#     parentObservationId, traceId, model, usageDetails):  https://js.reference.langfuse.com/interfaces/_langfuse_core.TraceWithFullDetails.html
#     and https://js.reference.langfuse.com/interfaces/_langfuse_core.ObservationsView.html
#   LangSmith run (span) data format (id, name, run_type, inputs, outputs, error, start_time, end_time, parent_run_id, trace_id, extra):
#     https://docs.langchain.com/langsmith/run-data-format
#   Phoenix REST API, list spans (data[].name, context.trace_id/span_id, span_kind, parent_id, start_time, end_time, status_code,
#     status_message, attributes, events):
#     https://arize.com/docs/phoenix/sdk-api-reference/rest-api/api-reference/spans/list-spans-with-simple-filters-no-dsl
#   OpenInference attributes (openinference.span.kind, llm.input_messages.N.message.*, tool.name, tool_call.*, input.value, output.value):
#     https://openinf.dev/spec/attributes/semantic-conventions.html and https://openinf.dev/spec/content/tool-calling.html
#   OpenTelemetry GenAI semantic conventions and OTLP/JSON:  https://opentelemetry.io/docs/specs/semconv/gen-ai/  https://opentelemetry.io/docs/specs/otlp/

from __future__ import annotations

import ast
import calendar
import json
import math
import re
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agentest.standards import VERSION
from agentest.standards.otel import BASE, INTERNAL, STATUS_ERROR, STEP, _args_of, _attrs, _hex, _loads, _msg, _unv, semconv

SOURCES = ("langfuse", "langsmith", "phoenix", "otel")
FRAMEWORK = {"langfuse": "Langfuse export", "langsmith": "LangSmith export", "phoenix": "Arize Phoenix export", "otel": "OpenTelemetry"}


class TraceImportError(ValueError):
    """The file is not a readable export of the named source. ``agentest import`` prints this and exits 2."""


# ---------------------------------------------------------------- reading files

def read_json_values(path: str | Path) -> list[Any]:
    """The JSON value of a file, or one value per line for JSON lines (what collectors and exporters write)."""
    p = Path(path)
    if not p.is_file():
        raise TraceImportError(f"{p} is not a file")
    text = p.read_text(encoding="utf-8-sig")
    try:
        return [json.loads(text)]
    except json.JSONDecodeError as whole:
        rows = [ln for ln in text.split("\n") if ln.strip()]
        if len(rows) > 1:
            try:
                return [json.loads(ln) for ln in rows]
            except json.JSONDecodeError:
                pass
        raise TraceImportError(f"{p} is not valid JSON ({whole.msg}, line {whole.lineno})") from None


def _records(values: list[Any], keys: tuple[str, ...]) -> list[dict]:
    """File values -> records: a list is its items, an object holding one of ``keys`` (``data``, ``runs``) is that list."""
    out: list[Any] = []
    for v in values:
        if isinstance(v, dict):
            inner = next((v[k] for k in keys if isinstance(v.get(k), list)), None)
            out += inner if inner is not None else [v]
        elif isinstance(v, list):
            out += v
        else:
            raise TraceImportError("expected a JSON object or a list of objects")
    for r in out:  # every item is tested, so a null item is reported too
        if not isinstance(r, dict):
            raise TraceImportError(f"expected objects, found {type(r).__name__}")
    return out


# ---------------------------------------------------------------- times and ids

_FRAC = re.compile(r"(\.\d{6})\d+")


def _ns(v: Any) -> int | None:
    """ISO 8601 text (naive times are UTC, as LangSmith writes them), or epoch seconds / milliseconds / microseconds / nanoseconds, to unix nanoseconds."""
    if v is None or v == "" or isinstance(v, bool):
        return None
    if isinstance(v, int):
        a = abs(v)
        if a < 10**11:
            return v * 10**9
        if a < 10**14:
            return v * 10**6
        if a < 10**17:
            return v * 10**3
        return v
    if isinstance(v, float):
        if not math.isfinite(v):
            return None
        a = abs(v)
        if a < 1e11:
            return int(v * 1e9)
        if a < 1e14:
            return int(v * 1e6)
        if a < 1e17:
            return int(v * 1e3)
        return int(v)
    s = _FRAC.sub(r"\1", str(v).strip())
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    dt = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    return calendar.timegm(dt.timetuple()) * 10**9 + dt.microsecond * 1000


_HEX = re.compile(r"^[0-9a-f]+$")


def _id(raw: Any, n: int, salt: str) -> str:
    """The source id when it already is a lowercase hex id of ``n`` digits (OTel style), else a stable hash of it."""
    s = str(raw or "").strip().lower().removeprefix("0x")
    return s if len(s) == n and _HEX.match(s) and set(s) != {"0"} else _hex(f"{salt}/{raw}", n)


# ---------------------------------------------------------------- messages

_ROLES = {"user": "user", "human": "user", "assistant": "assistant", "ai": "assistant", "model": "assistant", "system": "system",
          "developer": "system", "tool": "tool", "function": "tool"}
_LC_CLASSES = (("Human", "user"), ("AI", "assistant"), ("System", "system"), ("Tool", "tool"), ("Function", "tool"))
_TEXT_PARTS = (None, "text", "input_text", "output_text")


def _text(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return " ".join(t for t in (_text(x) for x in v) if t)
    if isinstance(v, dict) and v.get("type") in _TEXT_PARTS and isinstance(v.get("text"), str):
        return v["text"]
    return json.dumps(v, ensure_ascii=False, default=str)


def _call(tc: Any) -> dict | None:
    """A tool call in OpenAI shape ({id, function: {name, arguments}}) or LangChain shape ({id, name, args}) -> OpenAI shape."""
    if not isinstance(tc, dict):
        return None
    fn = tc["function"] if isinstance(tc.get("function"), dict) else tc
    name = fn.get("name") or tc.get("name")
    if not name:
        return None
    args = fn.get("arguments", fn.get("args", tc.get("args", tc.get("input", {}))))
    return {"id": str(tc.get("id") or tc.get("tool_call_id") or ""), "function": {"name": str(name), "arguments": args if args is not None else {}}}


def _one(m: dict) -> list[dict]:
    """One chat message (OpenAI, Anthropic content blocks, LangChain dict or serialized ``lc`` form) -> GenAI messages."""
    if m.get("lc") and isinstance(m.get("kwargs"), dict):
        cls = str((m.get("id") or [""])[-1])
        role = next((r for k, r in _LC_CLASSES if cls.startswith(k)), None) or _ROLES.get(str(m["kwargs"].get("role", "")).lower())
        body = m["kwargs"]
    else:
        body = m
        role = _ROLES.get(str(m.get("role") or m.get("type") or "").lower())
        if not ({"role", "content", "tool_calls"} & set(m)):
            return []
    if role is None:
        return []
    content, calls, results = body.get("content"), [], []
    if isinstance(content, list):  # content blocks
        texts = []
        for p in content:
            if isinstance(p, str):
                texts.append(p)
            elif isinstance(p, dict) and p.get("type") == "tool_use":
                calls.append(_call({"id": p.get("id"), "name": p.get("name"), "args": p.get("input")}))
            elif isinstance(p, dict) and p.get("type") == "tool_result":
                results.append(_msg("tool", _text(p.get("content")), call_id=str(p.get("tool_use_id") or "")))
            elif isinstance(p, dict) and p.get("type") in _TEXT_PARTS:
                texts.append(_text(p.get("text", p.get("content", ""))))
        content = " ".join(t for t in texts if t)
    elif content is not None and not isinstance(content, str):
        content = _text(content)
    ak = body.get("additional_kwargs")
    extra = body.get("tool_calls") or (ak.get("tool_calls") if isinstance(ak, dict) else None) or []
    if not isinstance(extra, list):
        extra = []
    fc = body.get("function_call") or (ak.get("function_call") if isinstance(ak, dict) else None)
    calls += [_call(tc) for tc in extra] + ([_call({"name": fc.get("name"), "arguments": fc.get("arguments")})] if isinstance(fc, dict) else [])
    calls = [c for c in calls if c]
    if role == "tool":
        return [_msg("tool", content or "", call_id=str(body.get("tool_call_id") or body.get("tool_use_id") or body.get("name") or ""))]
    out = results[:]
    if content or calls:
        out.insert(0, _msg(role, content or "", calls))
    return out


_WRAPPERS = ("output", "input", "answer", "result", "text", "question", "query", "prompt", "chatInput", "user_input", "content")


def messages_of(v: Any, role: str = "user", depth: int = 0) -> list[dict]:
    """Chat messages found in a recorded input or output, in whatever wrapper the source used: a plain string, a message, a list of
    messages (or a list of lists), ``{"messages": [...]}``, an OpenAI response (``choices``), a LangChain result (``generations``),
    or a single-field dict (``{"input": "..."}``)."""
    v = _loads(v)
    if v is None or v == "" or depth > 6:
        return []
    if isinstance(v, str):
        return [_msg(role, v)]
    if isinstance(v, list):
        return [m for x in v for m in messages_of(x, role, depth + 1)]
    if not isinstance(v, dict):
        return [_msg(role, str(v))]
    one = _one(v)
    if one:
        return one
    for key in ("messages", "message"):
        if v.get(key) not in (None, "", []):
            got = messages_of(v[key], role, depth + 1)
            if got:
                return got
    choices = v.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], dict):
        got = messages_of(choices[0].get("message") or choices[0].get("text"), "assistant", depth + 1)
        if got:
            return got
    gens = v.get("generations")
    if isinstance(gens, list) and gens:
        g = gens[0][0] if isinstance(gens[0], list) and gens[0] else gens[0]
        if isinstance(g, dict):
            got = messages_of(g.get("message") or g.get("text"), "assistant", depth + 1)
            if got:
                return got
    for key in _WRAPPERS:
        if isinstance(v.get(key), (str, list, dict)) and v[key] not in ("", [], {}):
            got = messages_of(v[key], role, depth + 1)
            if got:
                return got
    return [_msg(role, json.dumps(v, ensure_ascii=False, default=str))]


def _reply(msgs: list[dict]) -> dict | None:
    """The last assistant message that has text."""
    for m in reversed(msgs):
        if m["role"] == "assistant" and any(p.get("type") == "text" and str(p.get("content", "")).strip() for p in m["parts"]):
            return m
    return None


def _stringify(v: Any) -> str | None:
    return None if v is None else v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)


def _args_dict(v: Any) -> dict:
    """Tool arguments from a recorded tool input: an object, a JSON or Python-literal string of one, or whatever else (kept under ``input``)."""
    v = _loads(v)
    if isinstance(v, str):
        try:
            lit = ast.literal_eval(v.strip())
        except (ValueError, SyntaxError, MemoryError, RecursionError):
            return {"input": v} if v else {}
        v = lit if isinstance(lit, dict) else v
    if isinstance(v, dict):
        got = _args_of(v)
        return got if isinstance(got, dict) else {"input": got}
    return {} if v in (None, "") else {"input": v}


# ---------------------------------------------------------------- the shared emitter

@dataclass
class Node:
    """One step of a source trace, reduced to what an OTel GenAI span records. ``kind`` is chat, tool, agent or other (not emitted)."""

    ref: str
    parent: str
    name: str
    kind: str
    t0: int | None = None
    t1: int | None = None
    inp: Any = None
    out: Any = None
    error: str = ""
    model: str = ""
    tokens: tuple[int | None, int | None] = (None, None)
    call_id: str = ""
    args: dict = field(default_factory=dict)
    result: Any = None


@dataclass
class Imported:
    docs: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    traces: int = 0
    tool_calls: int = 0
    failed_tool_calls: int = 0


def _int(v: Any) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _link_calls(chats: list[tuple[Node, list[dict]]], tools: list[Node]) -> None:
    """Give each tool node the id (and, if it recorded none, the arguments) of the model's tool call it answers: the earliest unanswered
    call of the same name made by a model call that started no later than the tool."""
    pending: list[tuple[int, dict]] = []
    for n, (c, outs) in enumerate(chats):
        for m in outs:
            for p in m["parts"]:
                if p.get("type") == "tool_call":
                    if not p.get("id"):
                        p["id"] = f"call_{n}_{len(pending)}"
                    pending.append((c.t0 or 0, p))
    for t in sorted(tools, key=lambda x: x.t0 or 0):
        k = next((i for i, (t0, p) in enumerate(pending) if p.get("name") == t.name and t0 <= (t.t0 or 0) and (not t.call_id or t.call_id == p["id"])), None)
        if k is None:
            continue
        p = pending.pop(k)[1]
        t.call_id = t.call_id or p["id"]
        if not t.args and isinstance(p.get("arguments"), (dict, str)):
            t.args = _args_dict(p["arguments"])


def emit_trace(source: str, key: str, service: str, nodes: list[Node], trace_in: Any, trace_out: Any, conversation: str = "",
               t0: int | None = None, t1: int | None = None, error: str = "", imported: Imported | None = None) -> dict:
    """One trace -> one OTLP/JSON document: an ``invoke_agent`` root, ``chat`` spans, ``execute_tool`` spans."""
    tid = _id(key, 32, source)
    root_id = _hex(f"{tid}/root", 16)
    for i, n in enumerate(nodes):  # a source with no times keeps the order it listed
        if n.t0 is None:
            n.t0 = BASE + i * STEP
        if n.t1 is None or n.t1 < n.t0:
            n.t1 = n.t0 + STEP // 2
    emitted = {n.ref for n in nodes if n.kind in ("chat", "tool", "agent")}
    by_id = {n.ref: n for n in nodes}

    def owner(n: Node) -> Node | None:
        """Nearest emitted ancestor of a node, or None for the root."""
        seen: set[str] = set()
        p = by_id.get(n.parent)
        while p is not None and p.ref not in seen:
            if p.ref in emitted:
                return p
            seen.add(p.ref)
            p = by_id.get(p.parent)
        return None

    chats = [(n, messages_of(n.out, "assistant")) for n in nodes if n.kind == "chat"]
    tools = [n for n in nodes if n.kind == "tool"]
    _link_calls(chats, tools)
    outs_of = {id(c): m for c, m in chats}
    spans: list[dict] = []
    for n in sorted((x for x in nodes if x.ref in emitted), key=lambda x: x.t0 or 0):
        up = owner(n)
        span: dict[str, Any] = {"traceId": tid, "spanId": _id(n.ref, 16, tid), "parentSpanId": _id(up.ref, 16, tid) if up else root_id,
                                "kind": INTERNAL, "startTimeUnixNano": str(n.t0), "endTimeUnixNano": str(n.t1)}
        if n.kind == "chat":
            span.update(name=f"chat {n.model}".strip(), attributes=_attrs({
                "gen_ai.operation.name": "chat", "gen_ai.request.model": n.model,
                "gen_ai.usage.input_tokens": n.tokens[0], "gen_ai.usage.output_tokens": n.tokens[1],
                "gen_ai.input.messages": json.dumps(messages_of(n.inp, "user"), ensure_ascii=False),
                "gen_ai.output.messages": json.dumps(outs_of[id(n)], ensure_ascii=False),
                "error.type": "model_error" if n.error else None}))
        elif n.kind == "tool":
            result = n.result if n.result not in (None, "") else (n.error or None)
            span.update(name=f"execute_tool {n.name}", attributes=_attrs({
                "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": n.name, "gen_ai.tool.type": "function", "gen_ai.tool.call.id": n.call_id,
                "gen_ai.agent.name": up.name if up and up.kind == "agent" else None,
                "gen_ai.tool.call.arguments": json.dumps(n.args, ensure_ascii=False, sort_keys=True, default=str),
                "gen_ai.tool.call.result": _stringify(result), "error.type": "tool_error" if n.error else None}))
        else:
            span.update(name=f"invoke_agent {n.name}", attributes=_attrs({"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": n.name}))
        if n.error:
            span["status"] = {"code": STATUS_ERROR, "message": n.error[:200]}
        spans.append(span)
        if imported is not None and n.kind == "tool":
            imported.tool_calls += 1
            imported.failed_tool_calls += bool(n.error)
    # root: the trace's own input and output, else the first model call's messages and the last model reply
    ins = messages_of(trace_in, "user") or next((messages_of(c.inp, "user") for c, _ in chats if c.inp not in (None, "", [])), [])
    answer = _reply(messages_of(trace_out, "assistant")) or next((r for _, outs in reversed(chats) if (r := _reply(outs))), None)
    r0 = min([x for x in (t0, *(n.t0 for n in nodes)) if x is not None], default=BASE)
    r1 = max([x for x in (t1, *(n.t1 for n in nodes)) if x is not None], default=r0 + STEP)
    root = {"traceId": tid, "spanId": root_id, "parentSpanId": "", "name": f"invoke_agent {service}", "kind": INTERNAL,
            "startTimeUnixNano": str(r0), "endTimeUnixNano": str(max(r1, r0 + 1)),
            "attributes": _attrs({"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": service, "gen_ai.conversation.id": conversation,
                                  "gen_ai.input.messages": json.dumps(ins, ensure_ascii=False) if ins else None,
                                  "gen_ai.output.messages": json.dumps([answer], ensure_ascii=False) if answer else None,
                                  "error.type": "agent_error" if error else None, "agentest.error.message": error or None})}
    if error:
        root["status"] = {"code": STATUS_ERROR, "message": error[:200]}
    if imported is not None and not any(n.kind in ("chat", "tool") for n in nodes):
        imported.notes.append(f"{source} trace {key}: no model or tool steps were found, only its input and output were imported")
    return {"resourceSpans": [{"resource": {"attributes": _attrs({"service.name": service, "gen_ai.framework": FRAMEWORK[source],
                                                                    "agentest.import.source": source, "agentest.import.trace_id": key})},
                               "scopeSpans": [{"scope": {"name": "agentest.import", "version": VERSION},
                                               "schemaUrl": semconv()["pinned"]["schema_url"], "spans": [root, *spans]}]}]}


# ---------------------------------------------------------------- Langfuse

_LF_KIND = {"GENERATION": "chat", "TOOL": "tool", "AGENT": "agent"}


def _lf_traces(values: list[Any]) -> list[dict]:
    recs = _records(values, ("data",))
    for r in recs:
        if not ("observations" in r or "timestamp" in r or ("traceId" in r and "startTime" in r)):
            raise TraceImportError("langfuse: expected a trace (id, timestamp, observations) or an observation (traceId, startTime), "
                                   f"found an object with the fields {', '.join(sorted(r)[:6])}")
    traces = [r for r in recs if "observations" in r or "traceId" not in r]
    loose: dict[str, list[dict]] = {}
    for r in recs:
        if "observations" not in r and "traceId" in r:
            loose.setdefault(str(r["traceId"]), []).append(r)
    for tid, obs in loose.items():
        root = next((o for o in obs if not o.get("parentObservationId")), obs[0])
        traces.append({"id": tid, "name": root.get("name"), "observations": obs})
    return traces


def _asked_tools(obs: list[dict]) -> set[str]:
    """Names of the tools the model asked for in the generations of one trace."""
    return {str(p.get("name")) for o in obs if str(o.get("type")).upper() == "GENERATION"
            for m in messages_of(o.get("output"), "assistant") for p in m["parts"] if p.get("type") == "tool_call"}


def import_langfuse(values: list[Any], service: str | None = None) -> Imported:
    res = Imported()
    for tr in _lf_traces(values):
        if not isinstance(tr.get("observations") or [], list):
            raise TraceImportError("langfuse: observations must be a list")
        obs = [o for o in tr.get("observations") or [] if isinstance(o, dict)]
        asked = _asked_tools(obs)
        nodes = []
        for o in obs:
            typ = str(o.get("type") or "").upper()
            kind = _LF_KIND.get(typ) or ("tool" if str(o.get("name")) in asked else "other")
            ud = o.get("usageDetails") or o.get("usage") or {}
            ud = ud if isinstance(ud, dict) else {}
            failed = str(o.get("level") or "").upper() == "ERROR"
            n = Node(ref=str(o.get("id")), parent=str(o.get("parentObservationId") or ""), name=str(o.get("name") or typ.lower()), kind=kind,
                     t0=_ns(o.get("startTime")), t1=_ns(o.get("endTime")), inp=o.get("input"), out=o.get("output"),
                     error=str(o.get("statusMessage") or "error") if failed else "", model=str(o.get("model") or ""),
                     tokens=(_int(ud.get("input", ud.get("promptTokens"))), _int(ud.get("output", ud.get("completionTokens")))))
            if kind == "tool":
                n.args, n.result = _args_dict(o.get("input")), _loads(o.get("output"))
            nodes.append(n)
        key = str(tr.get("id") or f"trace{res.traces}")
        res.docs.append(emit_trace("langfuse", key, service or str(tr.get("name") or "agent"), nodes, tr.get("input"), tr.get("output"),
                                   conversation=str(tr.get("sessionId") or ""), t0=_ns(tr.get("timestamp")), imported=res))
        res.traces += 1
    return res


# ---------------------------------------------------------------- LangSmith

def _ls_flatten(runs: list[dict], parent: str = "", trace: str = "") -> list[dict]:
    out = []
    for r in runs:
        r = dict(r)
        kids = r.pop("child_runs", None)
        kids = kids if isinstance(kids, list) else []
        if parent and not r.get("parent_run_id"):
            r["parent_run_id"] = parent
        if trace and not r.get("trace_id"):
            r["trace_id"] = trace
        out.append(r)
        out += _ls_flatten([k for k in kids if isinstance(k, dict)], str(r.get("id")), str(r.get("trace_id") or r.get("id")))
    return out


def _ls_meta(run: dict) -> dict:
    extra = run.get("extra")
    meta = extra.get("metadata") if isinstance(extra, dict) else None
    return meta if isinstance(meta, dict) else {}


def _unwrap_output(v: Any) -> Any:
    """LangChain tools record ``{"output": X}`` where X may be a serialized ToolMessage: the result is its content."""
    v = _loads(v)
    if isinstance(v, dict) and set(v) == {"output"}:
        v = _loads(v["output"])
    if isinstance(v, dict) and v.get("lc") and isinstance(v.get("kwargs"), dict) and "content" in v["kwargs"]:
        return v["kwargs"]["content"]
    if isinstance(v, dict) and str(v.get("type")).lower() == "tool" and "content" in v:
        return v["content"]
    return v


def _tool_message(out: Any) -> dict:
    """The fields of the ToolMessage a LangChain tool run returned (``tool_call_id``, ``status``), if its output holds one."""
    v = _loads(out)
    v = _loads(v["output"]) if isinstance(v, dict) and set(v) == {"output"} else v
    if isinstance(v, dict) and v.get("lc") and isinstance(v.get("kwargs"), dict):
        return v["kwargs"]
    return v if isinstance(v, dict) else {}


def import_langsmith(values: list[Any], service: str | None = None) -> Imported:
    res = Imported()
    runs = _ls_flatten(_records(values, ("runs", "data")))
    for r in runs:
        if not r.get("id") or "run_type" not in r:
            raise TraceImportError("langsmith: a run has no id or run_type (expected the run fields of the LangSmith run data format)")
    by_id = {str(r["id"]): r for r in runs}

    def trace_of(r: dict) -> str:
        seen: set[str] = set()
        while r.get("parent_run_id") and str(r["parent_run_id"]) in by_id and str(r["id"]) not in seen:
            seen.add(str(r["id"]))
            r = by_id[str(r["parent_run_id"])]
        return str(r.get("trace_id") or r["id"])

    groups: dict[str, list[dict]] = {}
    for r in runs:
        groups.setdefault(trace_of(r), []).append(r)
    for key, rs in groups.items():
        root = next((r for r in rs if not r.get("parent_run_id") or str(r["parent_run_id"]) not in by_id), rs[0])
        nodes = []
        for r in rs:
            if r is root:
                continue
            rt = str(r.get("run_type") or "").lower()
            kind = {"llm": "chat", "tool": "tool"}.get(rt, "other")
            meta = _ls_meta(r)
            n = Node(ref=str(r["id"]), parent=str(r.get("parent_run_id") or ""), name=str(r.get("name") or rt), kind=kind,
                     t0=_ns(r.get("start_time")), t1=_ns(r.get("end_time")), inp=r.get("inputs"), out=r.get("outputs"),
                     error=str(r.get("error") or ""), model=str(meta.get("ls_model_name") or ""),
                     tokens=(_int(r.get("prompt_tokens")), _int(r.get("completion_tokens"))))
            if kind == "tool":
                ins = _loads(r.get("inputs"))
                wrapped = isinstance(ins, dict) and "input" in ins and set(ins) <= {"input", "tool_call_id", "config"}
                n.args = _args_dict(ins["input"] if wrapped else ins)
                n.result = _unwrap_output(r.get("outputs"))
                tm = _tool_message(r.get("outputs"))
                n.call_id = str(tm.get("tool_call_id") or (ins.get("tool_call_id") if isinstance(ins, dict) else "") or "")
                if str(tm.get("status")).lower() == "error":
                    n.error = n.error or "tool error"
            nodes.append(n)
        meta = _ls_meta(root)
        conv = str(meta.get("thread_id") or meta.get("conversation_id") or meta.get("session_id") or "")
        res.docs.append(emit_trace("langsmith", key, service or str(root.get("name") or "agent"), nodes, root.get("inputs"), root.get("outputs"),
                                   conversation=conv, t0=_ns(root.get("start_time")), t1=_ns(root.get("end_time")),
                                   error=str(root.get("error") or ""), imported=res))
        res.traces += 1
    return res


# ---------------------------------------------------------------- Phoenix

def _flatten(d: dict, prefix: str = "") -> dict:
    """Nested attributes -> OpenInference's flat dotted names (``llm.input_messages.0.message.role``). Flat input is unchanged."""
    out: dict[str, Any] = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            out.update(_flatten(v, key))
        elif isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            for i, x in enumerate(v):
                out.update(_flatten(x, f"{key}.{i}"))
        else:
            out[key] = v
    return out


def import_phoenix(values: list[Any], service: str | None = None) -> Imported:
    res = Imported()
    by_trace: dict[str, list[dict]] = {}
    for s in _records(values, ("data",)):
        ctx = s.get("context")
        if not isinstance(ctx, dict) or not ctx.get("span_id") or not ctx.get("trace_id"):
            raise TraceImportError("phoenix: a span has no context.trace_id / context.span_id (expected the Phoenix REST span list: data[].context)")
        by_trace.setdefault(str(ctx["trace_id"]), []).append(s)
    for key, group in by_trace.items():
        tid = _id(key, 32, "phoenix")
        sid = {str(s["context"]["span_id"]): _id(s["context"]["span_id"], 16, tid) for s in group}
        root = next((s for s in group if not s.get("parent_id") or str(s["parent_id"]) not in sid), group[0])
        out_spans = []
        for s in group:
            a = _flatten(s.get("attributes") if isinstance(s.get("attributes"), dict) else {})
            if s.get("span_kind") and "openinference.span.kind" not in a:
                a["openinference.span.kind"] = str(s["span_kind"]).upper()
            t0, t1 = _ns(s.get("start_time")), _ns(s.get("end_time"))
            if s is root:  # the root span carries the run's input and output as input.value / output.value
                if not any(k.startswith(("llm.input_messages", "gen_ai.input.messages")) for k in a) and a.get("input.value") not in (None, ""):
                    ins = messages_of(a["input.value"], "user")
                    if ins:
                        a["gen_ai.input.messages"] = json.dumps(ins, ensure_ascii=False)
                if not any(k.startswith(("llm.output_messages", "gen_ai.output.messages")) for k in a) and a.get("output.value") not in (None, ""):
                    reply = _reply(messages_of(a["output.value"], "assistant"))
                    if reply:
                        a["gen_ai.output.messages"] = json.dumps([reply], ensure_ascii=False)
            begin = t0 if t0 is not None else BASE
            sp: dict[str, Any] = {"traceId": tid, "spanId": sid[str(s["context"]["span_id"])],
                                  "parentSpanId": "" if s is root else sid.get(str(s.get("parent_id") or ""), ""),
                                  "name": str(s.get("name") or ""), "kind": INTERNAL, "startTimeUnixNano": str(begin),
                                  "endTimeUnixNano": str(t1 if t1 is not None and t1 >= begin else begin + 1), "attributes": _attrs(a)}
            if str(s.get("status_code") or "").upper() == "ERROR":
                sp["status"] = {"code": STATUS_ERROR, "message": str(s.get("status_message") or "")[:200]}
            evs = [{"name": str(e.get("name") or ""), "timeUnixNano": str(_ns(e.get("timestamp")) or begin),
                    "attributes": _attrs(_flatten(e.get("attributes") if isinstance(e.get("attributes"), dict) else {}))}
                   for e in (s.get("events") if isinstance(s.get("events"), list) else []) if isinstance(e, dict)]
            if evs:
                sp["events"] = evs
            out_spans.append(sp)
            if a.get("openinference.span.kind") == "TOOL":
                res.tool_calls += 1
                res.failed_tool_calls += "status" in sp
        svc = service or str(root.get("name") or "agent")
        res.docs.append({"resourceSpans": [{"resource": {"attributes": _attrs({"service.name": svc, "gen_ai.framework": FRAMEWORK["phoenix"],
                                                                                "agentest.import.source": "phoenix", "agentest.import.trace_id": key})},
                                            "scopeSpans": [{"scope": {"name": "agentest.import", "version": VERSION}, "spans": out_spans}]}]})
        res.traces += 1
    return res


# ---------------------------------------------------------------- OpenTelemetry

def _otlp_docs(p: Path) -> list[dict]:
    """OTLP traces of a file as one document per trace: OTLP/protobuf, OTLP/JSON, or OTLP/JSON lines (one export per line)."""
    from agentest.standards.otel import read_otlp_file, split_traces

    if p.suffix in (".pb", ".binpb", ".protobuf"):
        return read_otlp_file(p)
    vals = read_json_values(p)
    for v in vals:
        if not isinstance(v, dict) or not (isinstance(v.get("resourceSpans"), list) or isinstance(v.get("resourceLogs"), list)):
            raise TraceImportError("expected an OTLP/JSON trace export: an object with a resourceSpans list")
    return split_traces({"resourceSpans": [rs for d in vals for rs in d.get("resourceSpans", [])],
                         "resourceLogs": [rl for d in vals for rl in d.get("resourceLogs", [])]})


def import_otel(path: str | Path, service: str | None = None) -> Imported:
    from agentest.standards.otel import from_otlp, normalize

    res = Imported()
    p = Path(path)
    if not p.is_file():
        raise TraceImportError(f"{p} is not a file")
    try:
        docs = _otlp_docs(p)
    except TraceImportError:
        raise
    except (AttributeError, TypeError, KeyError, ValueError) as e:
        raise TraceImportError(f"{p} is not an OTLP trace export (expected an object with resourceSpans: {type(e).__name__})") from None
    if not docs:
        raise TraceImportError(f"{p} holds no spans (expected an OTLP trace export: an object with resourceSpans)")
    for d in docs:
        try:
            run = from_otlp(d)
            spans = [s for rs in d["resourceSpans"] for ss in rs.get("scopeSpans", []) for s in ss.get("spans", [])]
            genai = [s for s in spans if normalize({a["key"]: _unv(a.get("value", {})) for a in s.get("attributes", [])},
                                                   s.get("events"), s.get("name", "")).get("gen_ai.operation.name")]
        except (AttributeError, TypeError, KeyError, ValueError, IndexError) as e:
            raise TraceImportError(f"{p} holds a span this reader cannot read ({type(e).__name__}: {str(e)[:120]})") from None
        if not genai:
            raise TraceImportError(f"{p}: trace {run.trace_id or '?'} has {len(spans)} span(s) but none is a GenAI span (no gen_ai.operation.name, "
                                   "and no OpenInference or OpenLLMetry span kind). Instrument the agent with a GenAI-aware library, "
                                   "see docs/developers/INSTRUMENTING.md")
        res.tool_calls += len(run.tools)
        res.failed_tool_calls += sum(bool(t.error) for t in run.tools)
        res.traces += 1
        if service:
            for rs in d["resourceSpans"]:
                keep = [a for a in rs.get("resource", {}).get("attributes", []) if a.get("key") != "service.name"]
                rs["resource"] = {**rs.get("resource", {}), "attributes": [*keep, {"key": "service.name", "value": {"stringValue": service}}]}
        res.docs.append(d)
    return res


# ---------------------------------------------------------------- entry points

def convert(source: str, files: list[str], service: str | None = None) -> Imported:
    """Read export file(s) of ``source`` and return the OTLP documents (one per trace) with counts and notes."""
    if source not in SOURCES:
        raise TraceImportError(f"unknown source {source!r}; expected one of {', '.join(SOURCES)}")
    if source == "otel":  # each file is its own export; split_traces joins a trace that several files hold
        total = Imported()
        for f in files:
            try:
                part = import_otel(f, service)
            except TraceImportError as e:
                raise TraceImportError(str(e) if str(f) in str(e) else f"{f}: {e}") from None
            total.docs += part.docs
            total.traces += part.traces
            total.tool_calls += part.tool_calls
            total.failed_tool_calls += part.failed_tool_calls
        return total
    # the other sources read all files as one export, so a trace whose steps sit in several pages is still one trace
    values: list[Any] = []
    for f in files:
        try:
            values += read_json_values(f)
        except TraceImportError as e:
            raise TraceImportError(str(e) if str(f) in str(e) else f"{f}: {e}") from None
    try:
        return {"langfuse": import_langfuse, "langsmith": import_langsmith, "phoenix": import_phoenix}[source](values, service)
    except TraceImportError as e:
        raise TraceImportError(f"{', '.join(map(str, files))}: {e}" if len(files) == 1 else str(e)) from None
    except (AttributeError, TypeError, KeyError, IndexError, ValueError, RecursionError, OverflowError) as e:
        # a field of an unexpected type deep in the export: say so plainly instead of a traceback
        raise TraceImportError(f"{', '.join(map(str, files))}: a field has an unexpected shape for a {source} export "
                               f"({type(e).__name__}: {str(e)[:100]})") from None


def merge(docs: list[dict]) -> dict:
    """Many one-trace documents -> one OTLP/JSON document (resourceSpans, and resourceLogs when present)."""
    out: dict[str, Any] = {"resourceSpans": [rs for d in docs for rs in d.get("resourceSpans", [])]}
    logs = [rl for d in docs for rl in d.get("resourceLogs", [])]
    if logs:
        out["resourceLogs"] = logs
    return out


def write(docs: list[dict], out: str | Path) -> Path:
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(merge(docs), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return p


def cmd_import(args) -> int:
    """``agentest import SOURCE FILE... [-o OUT]``: convert an export into OTLP/JSON that ``agentest std run --otlp`` judges."""
    try:
        res = convert(args.source, args.files, getattr(args, "service", None))
    except TraceImportError as e:
        print(f"agentest import: {e}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else Path(Path(args.files[0]).stem + ".otlp.json")
    write(res.docs, out)
    for note in res.notes:
        print(f"note: {note}", file=sys.stderr)
    tools = f", {res.tool_calls} tool call(s)" + (f" ({res.failed_tool_calls} failed)" if res.failed_tool_calls else "")
    print(f"imported {res.traces} trace(s) from {args.source}{tools} -> {out}")
    print(f"next: agentest std run --otlp {out}")
    return 0
