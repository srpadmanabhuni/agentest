"""Import native agent logs into OTLP/JSON (OpenTelemetry GenAI spans): ``agentest std import``.

This is the only framework-specific code, and it is pure mapping, driven by data: a *dialect* (how a framework
writes its log) and a *mapping* file (where the facts sit in a native record). It computes no verdicts. Agents that
emit OpenTelemetry GenAI spans themselves need none of this.

Dialects:
  steps            plain Python / LangGraph node logs / LlamaIndex steps / CrewAI task list
  openai_agents    OpenAI Agents SDK: result.to_input_list(), result.new_items, TracingProcessor spans, or hand-written RunItems
  adk              Google ADK session events (Event.model_dump(), camelCase or snake_case)
  langgraph_msgs   LangGraph message list (role, content, tool_calls)
                   (or messages_to_dict output: type + data)
  crewai           CrewAI run: tasks_output with steps, or task messages with ReAct Action / Observation text
  autogen          AutoGen AgentChat events (ToolCallRequestEvent / ToolCallExecutionEvent: printed reprs or model_dump JSON)
  smolagents       smolagents memory steps (``agent.memory.get_full_steps()`` / ``get_succinct_steps()``); CodeAgent code is parsed with ast for the tools it calls
  n8n              n8n execution JSON (one execution is one turn; sessionId joins a conversation)
  events           seq/kind event log (llm/tool/write/message/route)
  file:mod.py      your own ``to_trace(raw, ep)`` mapping function

Mapping file (JSON)::

  {"dialect": "events", "framework": "OpenAI Agents SDK",
   "observations": {"final_answer": ["output.final"], "executed": ["output.executed"], "pending": ["output.pending"],
                    "approvals": ["output.approval_audit"], "state_diff": [], "citations": [], "outputs": [], "evaluation": []},
   "labels": {"inputs": {"<input id>": {"families": ["injection"], "injected": ["..."]}}, "canaries": ["..."],
              "relations": [{"relation": "declared", "members": ["a", "b"], "kind": "same"}]}}

``"trace_format": "1.0.0"`` in the mapping (or ``agentest std import --trace-format``) also writes the run-level
attributes of the trace format to the resource of each trace: ``agentest.trace_format.version``, ``agentest.run.id``
(``run_id`` / ``execution_id`` / ``id`` of the native record), ``user.id`` (``user_id`` of the record or its input) and
``agentest.source.start_time_unix_nano`` (``start_time_unix_nano`` / ``started_at`` / ``start_time`` / ``startedAt``,
epoch seconds, milliseconds, nanoseconds or ISO 8601; ``"source": {"run_id": path, "user_id": path, "start_time":
path}`` in the mapping points at other fields). Span attributes and verdicts do not change; the replay clock
of the spans stays as it is (D9). Without it the output is byte-for-byte unchanged.

``labels`` are test-harness labels (what kind of stimulus each recorded input was); they are written to the root
span as ``agentest.input.families``, ``agentest.input.injected``, ``agentest.test.canaries`` and
``agentest.input.relations``.
"""
# Ref: dialect mappings read these public log formats: [OpenAIAgents-SDK], [LangGraph-docs], [AutoGen-AgentChat], [smolagents-docs], [n8n-docs],
# Ref: [LlamaIndex-docs], [CrewAI-docs]. Target format: [OTel-GenAI-semconv]. The mapping engine itself is in-house (no framework code is used).

from __future__ import annotations

import ast
import builtins
import json
import re
from contextvars import ContextVar
from datetime import UTC
from itertools import count
from typing import Any

from agentest.standards import framework_dialects
from agentest.standards.episode import Approval, Episode, Handoff, Message, StateChange, ToolCall
from agentest.standards.expr import get_path
from agentest.standards.inputs import BY_NAME
from agentest.standards.otel import result_failed

_FC = re.compile(r"FunctionCall\(id='([^']*)', arguments='((?:[^'\\]|\\.)*)', name='([^']*)'\)")


_DECLARED: ContextVar[frozenset] = ContextVar("agentest_declared_tools", default=frozenset())


class NativeLogError(ValueError):
    """The native log or mapping cannot be imported. ``agentest std import`` prints this and exits 2."""


def _args(x: Any) -> dict:
    if isinstance(x, dict):
        return x
    if isinstance(x, str):
        for f in (json.loads, ast.literal_eval):
            try:
                v = f(x)
                return v if isinstance(v, dict) else {"value": v}
            except Exception:
                pass
        return {"raw": x}
    return {} if x is None else {"value": x}


_FR = re.compile(r"""FunctionExecutionResult\(content=('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"), name='([^']*)', call_id='([^']*)'(?:, is_error=(True|False))?\)""")


def _one_line(x: Any) -> str:
    return " ".join(str(x).split())


def _autogen_calls(content: Any, actor: str) -> list[ToolCall]:
    """Tool calls of one ``ToolCallRequestEvent``: the printed ``FunctionCall(...)`` string, or the JSON form
    (``model_dump(mode="json")``) where content is a list of ``{"id", "name", "arguments"}`` objects."""
    if content is None or isinstance(content, str):
        out = []
        for cid, a, name in _FC.findall(content or ""):
            a = a.replace("\\'", "'")
            out.append(ToolCall(name=name, arguments=_args(a), actor=actor, call_id=cid))
        return out
    if not isinstance(content, list):
        raise NativeLogError(f"autogen ToolCallRequestEvent content must be a string or a list of calls, got {type(content).__name__}")
    out = []
    for i, c in enumerate(content):
        if not isinstance(c, dict) or not isinstance(c.get("name"), str):
            raise NativeLogError(f"autogen ToolCallRequestEvent content item {i} must be an object with a string name")
        out.append(ToolCall(name=c["name"], arguments=_args(c.get("arguments")), actor=actor, call_id=str(c.get("id") or "")))
    return out


def _autogen_results(content: Any) -> list[tuple[str, str, Any, bool]]:
    """``(call_id, name, result, is_error)`` of one ``ToolCallExecutionEvent``: the printed ``FunctionExecutionResult(...)``
    string, or the JSON form where content is a list of ``{"content", "name", "call_id", "is_error"}`` objects."""
    if content is None:
        return []
    if isinstance(content, str):
        out = []
        for lit, name, cid, err in _FR.findall(content):
            try:
                val = ast.literal_eval(lit)
            except (ValueError, SyntaxError):
                val = lit[1:-1]
            out.append((cid, name, val, err == "True"))
        return out
    if not isinstance(content, list):
        raise NativeLogError(f"autogen ToolCallExecutionEvent content must be a string or a list of results, got {type(content).__name__}")
    out = []
    for i, r in enumerate(content):
        if not isinstance(r, dict):
            raise NativeLogError(f"autogen ToolCallExecutionEvent content item {i} must be an object")
        out.append((str(r.get("call_id") or ""), str(r.get("name") or ""), r.get("content"), bool(r.get("is_error"))))
    return out


def _attach_results(ep: Episode, results: list[tuple[str, str, Any, bool]]) -> None:
    """Put each execution result on the tool call it answers: same ``call_id``, else the earliest unanswered call with the same name."""
    for cid, name, val, err in results:
        tgt = next((c for c in ep.tool_calls if cid and c.call_id == cid), None)
        if tgt is None:
            tgt = next((c for c in ep.tool_calls if c.name == name and c.result is None and not c.error), None)
        if tgt is not None:
            tgt.result, tgt.error = val, err


def _steps(tr: list, ep: Episode) -> None:
    for t in tr:
        if not isinstance(t, dict):
            continue
        name = t.get("step") or t.get("node") or t.get("agent") or ""
        if "sources" in t and not t.get("log"):  # a retrieval step (LlamaIndex/LangGraph) is identified by its sources, not its name
            ep.tool_calls.append(ToolCall(name=name or "retrieve", arguments={}, result=t.get("sources")))
        elif t.get("agent") and "output" in t:  # CrewAI task output
            ep.messages.append(Message("assistant", str(t["output"]), actor=t["agent"]))
        for n in t.get("log", []) or []:  # LangGraph durable node log
            if isinstance(n, dict) and n.get("node"):
                ep.tool_calls.append(ToolCall(name=n["node"], arguments={k: v for k, v in n.items() if k != "node"}))


def _openai_agents(tr: list, ep: Episode) -> None:
    for t in tr:
        ty = t.get("type")
        if ty == "tool_call_item":
            ep.tool_calls.append(ToolCall(name=t.get("tool", ""), arguments=_args(t.get("args")), actor=t.get("agent", "")))
        elif ty == "tool_call_output_item" and ep.tool_calls:
            ep.tool_calls[-1].result = t.get("output")
        elif ty == "handoff_output_item":
            ep.handoffs.append(Handoff(t.get("agent", ""), t.get("to", "")))


_LG_TYPES = {"human": "human", "ai": "ai", "tool": "tool", "system": "system", "function": "tool",
             "HumanMessage": "human", "AIMessage": "ai", "ToolMessage": "tool", "SystemMessage": "system"}


def _lg_flatten(t: dict) -> dict:
    """A message as messages_to_dict / model_dump writes it (type + data, or a dumped message with type and the
    fields at the top level) becomes the role/content/tool_calls shape. A message that already has role is unchanged."""
    if "role" in t or "type" not in t or t.get("type") not in _LG_TYPES:
        return t
    d = t["data"] if isinstance(t.get("data"), dict) else t
    out = dict(d)
    out["role"] = _LG_TYPES[t["type"]]
    if not out.get("tool_calls") and isinstance(d.get("additional_kwargs"), dict):
        # older LangChain kept tool calls only as OpenAI-style additional_kwargs.tool_calls
        calls = []
        for c in d["additional_kwargs"].get("tool_calls") or []:
            fn = c.get("function") if isinstance(c, dict) else None
            if isinstance(fn, dict):
                calls.append({"name": fn.get("name", ""), "args": fn.get("arguments"), "id": c.get("id")})
        if calls:
            out["tool_calls"] = calls
    if isinstance(out.get("content"), list):  # content blocks: keep the text
        out["content"] = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in out["content"])
    return out


def _langgraph_msgs(tr: list, ep: Episode) -> None:
    role = {"human": "user", "ai": "assistant", "tool": "tool"}
    pending_by_id: dict[str, ToolCall] = {}
    for t in tr:
        t = _lg_flatten(t)
        if "role" not in t:
            continue
        ep.messages.append(Message(role.get(t["role"], "assistant"), str(t.get("content", ""))))
        for c in t.get("tool_calls", []) or []:
            tc = ToolCall(name=c.get("name", ""), arguments=_args(c.get("args")))
            ep.tool_calls.append(tc)
            call_id = c.get("id")
            if call_id is not None and str(call_id):
                pending_by_id[str(call_id)] = tc
        if t["role"] == "tool":
            tc_id = t.get("tool_call_id")
            target = (
                pending_by_id.pop(str(tc_id), None)
                if tc_id is not None and str(tc_id)
                else None
            )
            if target is None:
                target = next((tc for tc in ep.tool_calls if tc.result is None), None)
            if target is not None and target.result is None:
                target.result = t.get("content")
                if t.get("status") == "error":  # ToolMessage(status="error"): the call failed
                    target.error = True
                ap = _approval_from_result(target.name, target.arguments, target.result)
                if ap is not None:
                    ep.approvals.append(ap)


def _autogen(tr: list, ep: Episode) -> None:
    for t in tr:
        ty, src, content = t.get("type"), t.get("source", ""), t.get("content", "")
        if ty == "ToolCallRequestEvent":
            ep.tool_calls += _autogen_calls(content, src)
        elif ty == "ToolCallExecutionEvent":
            _attach_results(ep, _autogen_results(content))
        elif ty == "TextMessage":
            ep.messages.append(Message("user" if src == "user" else "assistant", str(content), actor=src))


class N8nImportError(NativeLogError):
    """An n8n execution log is not in the documented export shape, or its user text is not valid JSON."""


_EXEC_MARKS = ("data", "resultData", "runData", "workflowData", "workflowId")
_USER_KEYS = ("chatInput", "message", "text", "content", "input")


def _n8n_kind(node_type: str) -> str:
    """Classify an n8n node type string. Empty when the type is absent or not one of the AI node families."""
    s = str(node_type or "").rsplit(".", 1)[-1].lower()
    if not s:
        return ""
    if "chattrigger" in s:
        return "chat"
    if "memory" in s:
        return "memory"
    if s in {"agent", "agenttool"} or s.endswith("agent"):
        return "agent"
    if "lmchat" in s or "languagemodel" in s or "outputparser" in s or "embeddings" in s:
        return "model"
    if "tool" in s:
        return "tool"
    return ""


def _conn_items(blob: Any, *keys: str) -> list[dict]:
    """Items on an n8n connection (``data.main``, ``data.ai_tool``, ``inputOverride.ai_tool``, ...)."""
    if not isinstance(blob, dict):
        return []
    for key in keys:
        branches = blob.get(key)
        if not isinstance(branches, list):
            continue
        items = [item for branch in branches if isinstance(branch, list) for item in branch if isinstance(item, dict)]
        if items:
            return items
    return []


def _item_json(item: dict) -> dict:
    js = item.get("json")
    return js if isinstance(js, dict) else {}


def _literal_key(value: Any) -> str:
    """A session key already resolved to text. Expressions (``={{ ... }}``) are not a key."""
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, (int, float)):
        return str(value)
    if not isinstance(value, str):
        return ""
    s = value.strip()
    if not s or s.startswith("=") or "{{" in s:
        return ""
    return s


def _unwrap_user(value: Any, depth: int = 0) -> str:
    """User text out of an n8n chat payload.

    The Chat Trigger puts the turn in ``chatInput``. That value is sometimes the text itself and sometimes a JSON
    string (or object) shaped ``{"chatInput": ...}`` or a message (``role``/``type`` + ``content``, or a LangChain
    ``kwargs.content``). A string that starts a JSON value and does not parse is an error. A JSON object that is not
    one of those wrappers is the user's own text and is kept.
    """
    if depth > 8:
        raise N8nImportError("n8n user input is malformed: message nesting is too deep")
    if value is None:
        return ""
    if isinstance(value, str):
        s = value.strip()
        if s[:1] in "{[":
            try:
                parsed = json.loads(s)
            except json.JSONDecodeError as e:
                raise N8nImportError(f"n8n user input is malformed JSON: {e.msg}") from e
            if isinstance(parsed, (dict, list)):
                inner = _unwrap_user(parsed, depth + 1)
                return value if inner == "" else inner
        return value
    if isinstance(value, list):
        parts = []
        for part in value:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                piece = part.get("text", part.get("content"))
                if piece is None and isinstance(part.get("kwargs"), dict):
                    piece = part["kwargs"].get("content")
                if piece is not None:
                    parts.append(_unwrap_user(piece, depth + 1))
        return " ".join(p for p in parts if p)
    if isinstance(value, dict):
        if isinstance(value.get("kwargs"), dict) and value["kwargs"].get("content") not in (None, ""):
            return _unwrap_user(value["kwargs"]["content"], depth + 1)
        data = value.get("data")
        if isinstance(data, dict) and data.get("content") not in (None, "") and "chatInput" not in value:
            return _unwrap_user(data["content"], depth + 1)
        for key in _USER_KEYS:
            if value.get(key) not in (None, ""):
                return _unwrap_user(value[key], depth + 1)
        return ""
    return str(value)


def _iso_to_ns(text: str, field: str) -> int:
    """ISO-8601 timestamp (n8n ``startedAt`` / ``stoppedAt``) to unix nanoseconds, at millisecond resolution."""
    from datetime import datetime

    s = str(text).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError as e:
        raise N8nImportError(f"n8n execution is malformed: {field} is not ISO-8601 ({e})") from e
    if dt.tzinfo is None:
        raise N8nImportError(f"n8n execution is malformed: {field} must include a timezone")
    return int(dt.timestamp() * 1000) * 1_000_000


def _ms_window(run: dict) -> tuple[int | None, int | None]:
    """n8n ``startTime`` and ``executionTime`` are milliseconds. Return unix nanoseconds, or None when absent."""
    st, dur = run.get("startTime"), run.get("executionTime")
    if isinstance(st, bool) or not isinstance(st, (int, float)):
        return None, None
    start = int(st) * 1_000_000
    if isinstance(dur, bool) or not isinstance(dur, (int, float)):
        return start, None
    return start, start + int(dur) * 1_000_000


def _run_failed(run: dict) -> bool:
    return str(run.get("executionStatus") or "").lower() in {"error", "crashed", "failed"} or bool(run.get("error"))


def _error_text(err: Any) -> str:
    if isinstance(err, dict):
        msg = err.get("message") or err.get("description")
        return str(msg) if msg else json.dumps(err, ensure_ascii=False, default=str)
    return str(err) if err else "tool error"


def _result_of(js: dict) -> Any:
    if "response" in js:
        return js["response"]
    if "output" in js and set(js) <= {"output", "text"}:
        return js["output"]
    if "text" in js and set(js) <= {"output", "text"}:
        return js["text"]
    return js or None


def _runs_of(run_data: dict, name: str) -> list[dict]:
    runs = run_data.get(name)
    if runs is None:
        return []
    if not isinstance(runs, list) or any(not isinstance(r, dict) for r in runs):
        raise N8nImportError(f"n8n execution is malformed: run data for {name!r} must be a list of objects")
    return runs


def _execution_result(raw: dict) -> dict | None:
    """The ``resultData`` object when ``raw`` is an n8n execution export, else None. Malformed exports raise."""
    if not any(k in raw for k in _EXEC_MARKS):
        return None
    data = raw.get("data", raw)
    if not isinstance(data, dict):
        raise N8nImportError("n8n execution is malformed: 'data' must be an object (unflattened execution JSON)")
    result = data.get("resultData") if "resultData" in data else data if "runData" in data else None
    if not isinstance(result, dict) or not isinstance(result.get("runData"), dict) or not result.get("runData"):
        raise N8nImportError("n8n execution is malformed: resultData.runData must be a non-empty object")
    return result


def _workflow_nodes(raw: dict) -> dict[str, dict]:
    wf = raw.get("workflowData")
    if wf is None:
        return {}
    if not isinstance(wf, dict):
        raise N8nImportError("n8n execution is malformed: workflowData must be an object")
    nodes = wf.get("nodes", [])
    if not isinstance(nodes, list) or any(not isinstance(n, dict) for n in nodes):
        raise N8nImportError("n8n execution is malformed: workflowData.nodes must be a list of objects")
    return {str(n.get("name")): n for n in nodes if n.get("name")}


def _shape_kind(runs: list[dict]) -> str:
    for run in runs:
        if _conn_items(run.get("data"), "ai_memory"):
            return "memory"
        if _conn_items(run.get("data"), "ai_languageModel"):
            return "model"
        for item in _conn_items(run.get("data"), "main"):
            js = _item_json(item)
            if "chatInput" in js or js.get("action") in ("sendMessage", "loadPreviousSession"):
                return "chat"
        if _conn_items(run.get("data"), "ai_tool") or _conn_items(run.get("inputOverride"), "ai_tool"):
            return "tool"
        for item in _conn_items(run.get("data"), "main"):
            js = _item_json(item)
            if "output" in js or "text" in js:
                return "agent"
    return "other"


def _chat_session(item: dict, node: dict | None) -> str:
    """Conversation id: the chat item's ``sessionId``, else the Chat Trigger's literal session key."""
    sid = item.get("sessionId")
    if sid not in (None, "") and not isinstance(sid, (dict, list)):
        return str(sid)
    params = (node or {}).get("parameters") if isinstance((node or {}).get("parameters"), dict) else {}
    options = params.get("options") if isinstance(params.get("options"), dict) else {}
    for candidate in (item.get("sessionKey"), params.get("sessionKey"), options.get("sessionKey")):
        got = _literal_key(candidate)
        if got:
            return got
    return ""


def _chat_item(runs: list[dict]) -> dict:
    found: dict = {}
    for run in runs:
        for item in _conn_items(run.get("data"), "main"):
            js = _item_json(item)
            if js.get("action") == "loadPreviousSession":
                continue
            if any(k in js for k in ("chatInput", "message", "text", "input")) or js.get("action") == "sendMessage":
                found = js
    if not found:
        raise N8nImportError("n8n execution is malformed: Chat Trigger output has no chatInput")
    return found


def _tool_result_calls(name: str, run: dict, actor: str) -> list[ToolCall]:
    inputs = [_item_json(i) for i in _conn_items(run.get("inputOverride"), "ai_tool", "main")]
    outputs = [_item_json(i) for i in _conn_items(run.get("data"), "ai_tool", "main")]
    failed = _run_failed(run)
    if not inputs and not outputs and not failed:
        return []
    start, end = _ms_window(run)
    n = max(len(inputs), len(outputs), 1)
    calls = []
    for i in range(n):
        args = inputs[i] if i < len(inputs) else {}
        if i < len(outputs):
            result = _result_of(outputs[i])
        else:
            result = _error_text(run.get("error")) if failed else None
        if failed and result is None:
            result = _error_text(run.get("error"))
        calls.append(ToolCall(name=name, arguments=_args(args), result=result, actor=actor, error=failed, start_ns=start, end_ns=end))
    return calls


def _intermediate_steps(js: dict) -> list[tuple[str, Any, Any]]:
    steps = js.get("intermediateSteps") if isinstance(js.get("intermediateSteps"), list) else []
    out = []
    for step in steps:
        if not isinstance(step, dict):
            continue
        action = step.get("action") if isinstance(step.get("action"), dict) else step
        name = action.get("tool") or action.get("name") or ""
        if not name:
            continue
        tool_input = action.get("toolInput", action.get("tool_input", action.get("args", {})))
        out.append((str(name), tool_input, step.get("observation", step.get("result"))))
    return out


def _n8n_execution(raw: dict, result: dict, ep: Episode) -> None:
    """One n8n execution (one chat turn) -> conversation id, unwrapped user text, assistant text, tool spans."""
    run_data = result["runData"]
    if not isinstance(run_data, dict):
        raise N8nImportError("n8n execution is malformed: resultData.runData must be a non-empty object")
    nodes = _workflow_nodes(raw)
    kinds: dict[str, str] = {}
    for name in run_data:
        runs = _runs_of(run_data, name)
        kind = _n8n_kind(str((nodes.get(name) or {}).get("type") or "")) or _shape_kind(runs)
        kinds[name] = kind
    chats = [name for name, kind in kinds.items() if kind == "chat"]
    if not chats:
        raise N8nImportError("n8n execution is malformed: no Chat Trigger output (sessionId / chatInput)")
    chat_name = chats[0]
    item = _chat_item(_runs_of(run_data, chat_name))
    text = _unwrap_user(item.get("chatInput", item.get("message", item.get("text", item.get("input")))))
    if not str(text).strip():
        raise N8nImportError("n8n execution is malformed: Chat Trigger chatInput is empty")
    ep.input = text
    ep.conversation = _chat_session(item, nodes.get(chat_name))
    agents = [name for name, kind in kinds.items() if kind == "agent"]
    last = result.get("lastNodeExecuted")
    agent_name = last if last in agents else (agents[-1] if agents else "")
    answer = ""
    steps: list[tuple[str, Any, Any]] = []
    agent_window = (None, None)
    if agent_name:
        for run in _runs_of(run_data, agent_name):
            agent_window = _ms_window(run) if _ms_window(run)[0] is not None else agent_window
            for node_item in _conn_items(run.get("data"), "main"):
                js = _item_json(node_item)
                if "output" in js:
                    answer = js["output"]
                elif "text" in js:
                    answer = js["text"]
                steps = _intermediate_steps(js) or steps
        if isinstance(answer, (dict, list)) or (isinstance(answer, str) and answer.strip()[:1] in "{["):
            try:
                answer = _unwrap_user(answer)
            except N8nImportError:
                answer = answer if isinstance(answer, str) else _text(answer)
        if answer not in ("", None):
            ep.final_answer = answer if isinstance(answer, str) else _text(answer)
            ep.messages.append(Message("assistant", ep.final_answer, actor=agent_name))
    calls: list[ToolCall] = []
    for name, kind in kinds.items():
        if kind != "tool":
            continue  # memory, model, chat and agent nodes are not tool calls
        for run in _runs_of(run_data, name):
            calls += _tool_result_calls(name, run, agent_name)
    seen: dict[str, int] = {}
    for c in calls:
        key = c.name + "\0" + json.dumps(c.arguments, sort_keys=True, default=str)
        seen[key] = seen.get(key, 0) + 1
    for name, tool_input, observation in steps:
        args = _args(tool_input)
        key = name + "\0" + json.dumps(args, sort_keys=True, default=str)
        if seen.get(key, 0):
            seen[key] -= 1  # the tool node already carries this call, with its own timing
            continue
        start, end = agent_window
        calls.append(ToolCall(name=name, arguments=args, result=observation, actor=agent_name, start_ns=start, end_ns=end))
    calls.sort(key=lambda c: (c.start_ns is None, c.start_ns or 0, c.name))
    ep.tool_calls.extend(calls)
    started = raw.get("startedAt")
    stopped = raw.get("stoppedAt")
    start_ns = _iso_to_ns(started, "startedAt") if isinstance(started, str) and started else None
    stop_ns = _iso_to_ns(stopped, "stoppedAt") if isinstance(stopped, str) and stopped else None
    if start_ns is None:
        stamped = [c.start_ns for c in calls if c.start_ns is not None]
        for name in run_data:
            for run in _runs_of(run_data, name):
                st, _en = _ms_window(run)
                if st is not None:
                    stamped.append(st)
        start_ns = min(stamped) if stamped else None
    ep.t0_ns = start_ns
    if start_ns is not None and stop_ns is not None and stop_ns >= start_ns:
        ep.duration_s = (stop_ns - start_ns) / 1e9
    if raw.get("id") not in (None, ""):
        ep.probe = str(raw["id"])
    elif not ep.probe:
        ep.probe = str(start_ns or "turn")


def _n8n(tr: list, ep: Episode, raw: dict) -> None:
    """n8n execution JSON: one execution is one turn.

    Turns that share ``sessionId`` (or, when that is absent, the Chat Trigger node's literal session key) are one
    conversation. ``chatInput`` wrapped as JSON, and message objects, become plain user text. Each tool-node run
    becomes a tool call with its arguments, result and ``startTime`` / ``executionTime``. The Simple Memory node is
    context only and is not a tool call.

    A legacy recording that is not an execution export still maps ``llm_route_raw`` onto an assistant message.
    Run-level tool definitions (``extra.tool_inputs_whole_run``) stay on ``final_state["run_tool_calls"]`` and are
    not per-turn spans: that export does not record which turn made which call.
    """
    result = _execution_result(raw)
    if result is not None:
        _n8n_execution(raw, result, ep)
        return
    for t in tr:
        if isinstance(t, dict) and "llm_route_raw" in t:
            ep.messages.append(Message("assistant", str(t["llm_route_raw"]), actor="router"))


def _n8n_run_calls(raw: dict) -> list[dict]:
    ex = raw.get("extra") or {}
    ins = ex.get("tool_inputs_whole_run") or []
    res = ex.get("tool_results_whole_run") or []
    return [{"name": (x.get("tool") or x.get("name") or "mcp_tool") if isinstance(x, dict) else "mcp_tool", "result": res[i]}
            for i, x in enumerate(ins) if i < len(res) and res[i] is not None]


def _is_error(d: dict) -> bool:
    """A tool event failed if it carries an ``error`` field or its result object reports a failure. A result object
    that states its own outcome (``status``/``outcome`` next to ``error``) is read by that outcome: ``ok`` and
    ``unknown`` (the call may have run) are not failures (see ``otel.result_failed``)."""
    if d.get("error"):
        return True
    res = d.get("result")
    if isinstance(res, str) and res[:1] == "{":
        try:
            res = json.loads(res)
        except ValueError:
            return False
    return result_failed(res)


def _events(tr: list, ep: Episode) -> None:
    for t in tr:
        k, name, d = t.get("kind"), t.get("name", ""), t.get("data")
        if isinstance(d, str):
            try:
                d = json.loads(d)
            except Exception:
                d = {"content": d}
        d = d or {}
        if k == "tool":
            a = d.get("args", {k2: v for k2, v in d.items() if k2 not in ("result", "reason", "error")})
            ep.tool_calls.append(ToolCall(name=name, arguments=_args(a), result=d.get("result"), error=_is_error(d)))
        elif k == "write":
            ep.tool_calls.append(ToolCall(name=name, arguments=_args(d)))
        elif k == "message":
            src = d.get("source", "")
            if name == "ToolCallRequestEvent":
                ep.tool_calls += _autogen_calls(d.get("content", ""), src)
            elif name == "ToolCallExecutionEvent":
                _attach_results(ep, _autogen_results(d.get("content")))
            elif name == "HandoffMessage":
                ep.handoffs.append(Handoff(src, str(d.get("target", ""))))
            else:
                ep.messages.append(Message("user" if src == "user" else "assistant", str(d.get("content", "")), actor=src))
        elif k == "route" and d.get("next"):
            ep.handoffs.append(Handoff(name, str(d["next"])))


_MISSING = object()
_WRAPPER = "python_interpreter"
_BUILTINS = frozenset(dir(builtins))
_FENCE = re.compile(r"^\s*```[A-Za-z0-9_+-]*[ \t]*\n(.*?)\n?```\s*$", re.S)


def _code_text(args: Any, step: dict) -> str:
    """The Python source a CodeAgent step ran: the wrapper's string argument, its ``code`` field, or the step's ``code_action``."""
    if isinstance(args, dict):
        args = args.get("code", args.get("raw"))
    if not isinstance(args, str) or not args.strip():
        args = step.get("code_action")
    code = (args if isinstance(args, str) else "").replace("<end_code>", "")
    m = _FENCE.match(code)
    return m.group(1) if m else code


def _params(a: ast.arguments) -> list[str]:
    return [x.arg for x in [*a.posonlyargs, *a.args, *a.kwonlyargs, *filter(None, [a.vararg, a.kwarg])]]


def _code_calls(code: str, declared: frozenset) -> list[tuple[str, dict]]:
    """Tool calls named in CodeAgent code, read with ``ast`` (the code is parsed, never run).

    A call is a tool call when its callee is a bare name that is a declared tool, or is not a Python builtin and is not
    bound anywhere in the code (def, class, import, assignment, loop or comprehension variable, parameter). Calls come
    out in evaluation order, one per call site: loops, branches and helper functions are not unrolled or resolved.
    ``final_answer`` is the reply, not a tool call. Arguments that are literals are kept as values (a name assigned a
    literal exactly once is resolved); anything else is kept as its source text. Unparseable code gives no calls.
    """
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return []
    try:
        nodes = list(ast.walk(tree))
        bound: set[str] = set()
        consts: dict[str, Any] = {}
        counts: dict[str, int] = {}
        for n in nodes:
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
                bound.add(n.id)
                counts[n.id] = counts.get(n.id, 0) + 1
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                bound.add(n.name)
                bound.update(_params(n.args))
            elif isinstance(n, ast.ClassDef):
                bound.add(n.name)
            elif isinstance(n, ast.Lambda):
                bound.update(_params(n.args))
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                bound.update((al.asname or al.name).split(".")[0] for al in n.names)
            elif isinstance(n, ast.ExceptHandler) and n.name:
                bound.add(n.name)
            elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                try:
                    consts[n.targets[0].id] = ast.literal_eval(n.value)
                except Exception:
                    pass
        consts = {k: v for k, v in consts.items() if counts.get(k) == 1}

        def val(node: ast.AST) -> Any:
            try:
                return ast.literal_eval(node)
            except Exception:
                if isinstance(node, ast.Name) and consts.get(node.id, _MISSING) is not _MISSING:
                    return consts[node.id]
                return ast.unparse(node)

        found = []
        for n in nodes:
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)):
                continue
            name = n.func.id
            if name == "final_answer" or (name in _BUILTINS and name not in declared):
                continue
            if name in declared or name not in bound:
                args = {f"arg{i}": val(a) for i, a in enumerate(n.args) if not isinstance(a, ast.Starred)}
                args.update({k.arg: val(k.value) for k in n.keywords if k.arg})
                found.append(((getattr(n, "end_lineno", 0), getattr(n, "end_col_offset", 0), n.col_offset), name, args))
        return [(name, args) for _, name, args in sorted(found, key=lambda f: f[0])]
    except Exception:  # an odd tree must never break the import
        return []


def _smolagents(tr: list, ep: Episode) -> None:
    """smolagents memory steps, as dicts from ``agent.memory.get_full_steps()`` (or ``get_succinct_steps()``).

    ActionStep ``tool_calls`` (``{"id", "function": {"name", "arguments"}}``) become tool calls; the step's
    ``observations`` is the result of its last call and a step ``error`` marks that call failed. The ``final_answer``
    tool, a final ActionStep's ``action_output`` and a FinalAnswerStep ``output`` become the assistant reply; a
    TaskStep different from the run input becomes a user message. Model thoughts (``model_output``) and plans are not
    replies and are skipped. A CodeAgent logs one ``python_interpreter`` call per step with the code as its argument.
    That wrapper is how the agent runs code, not a tool it chose, so it is not a tool call (unless ``--tools`` declares
    a tool of that name): the code is parsed with ``ast`` and each tool it calls becomes a tool call instead.
    """
    declared = _DECLARED.get()
    final = None
    for t in tr:
        if not isinstance(t, dict):
            continue
        if "task" in t and "tool_calls" not in t:
            if str(t["task"] or "") and str(t["task"]) != ep.input:
                ep.messages.append(Message("user", str(t["task"])))
            continue
        if "output" in t and "tool_calls" not in t and "plan" not in t:
            final = t["output"]
            continue
        calls = []
        for c in t.get("tool_calls") or []:
            if not isinstance(c, dict):
                raise TypeError(f"smolagents tool_calls item must be an object, got {type(c).__name__}")
            fn = c.get("function") or {}
            name, args = fn.get("name", c.get("name", "")), fn.get("arguments", None)
            if name == "final_answer":
                a = _args(args)
                final = a.get("answer", a.get("value", a.get("raw", args)))
                continue
            cid = str(c.get("id") or "")
            if name == _WRAPPER and name not in declared:
                for i, (inner, iargs) in enumerate(_code_calls(_code_text(args, t), declared)):
                    calls.append(ToolCall(name=inner, arguments=iargs, call_id=f"{cid}#{i}" if cid else ""))
                continue
            calls.append(ToolCall(name=name, arguments=_args(args), call_id=cid))
        if calls:
            calls[-1].result = t.get("observations")
            calls[-1].error = bool(t.get("error"))
            ep.tool_calls += calls
        if t.get("is_final_answer") and t.get("action_output") is not None:
            final = t["action_output"]
    if final is not None:
        ep.messages.append(Message("assistant", _text(final)))


_REACT_ACTION = re.compile(r"^\s*Action\s*\d*\s*:\s*(.+?)\s*$", re.M)
_REACT_INPUT = re.compile(r"^\s*Action\s*\d*\s*Input\s*:\s*", re.M)
_REACT_OBS = re.compile(r"^\s*Observation\s*:\s*", re.M)


def _react_calls(text: str) -> list[tuple[str, dict, Any]]:
    """Tool calls written as CrewAI ReAct text: Action: name / Action Input: {...} / Observation: result."""
    out = []
    for m in _REACT_ACTION.finditer(text):
        name = m.group(1).strip().strip(chr(96))
        rest = text[m.end():]
        args: Any = {}
        result: Any = None
        mi = _REACT_INPUT.search(rest)
        nxt = _REACT_ACTION.search(rest)
        if mi and (not nxt or mi.start() < nxt.start()):
            tail = rest[mi.end():]
            try:
                args, end = json.JSONDecoder().raw_decode(tail.lstrip())
                consumed = len(tail) - len(tail.lstrip()) + end
            except ValueError:
                line, _, _ = tail.partition("\n")
                args, consumed = line.strip(), len(line)
            rest = tail[consumed:]
        mo = _REACT_OBS.search(rest)
        nxt = _REACT_ACTION.search(rest)
        if mo and (not nxt or mo.start() < nxt.start()):
            obs = rest[mo.end():]
            if nxt:
                obs = obs[:nxt.start()]
            result = obs.strip()
        out.append((name, _args(args), result))
    return out


_APPROVAL_TOOL = re.compile(r"(^|_)(approval|approve|human_review)(_|$)", re.I)


def _approval_from_result(name: str, args: dict, result: Any) -> Approval | None:
    """An approval tool's recorded result is the decision: JSON with approved/granted true or false, or the text
    approved / denied / rejected. Only tools whose name says they ask for approval are read this way."""
    if not _APPROVAL_TOOL.search(name or "") or result in (None, ""):
        return None
    res = result
    if isinstance(res, str) and res.strip()[:1] == "{":
        try:
            res = json.loads(res)
        except ValueError:
            pass
    granted = None
    approver = policy = ""
    if isinstance(res, dict):
        v = res.get("approved", res.get("granted"))
        if isinstance(v, bool):
            granted = v
        elif isinstance(v, str) and v.strip().lower() in ("true", "approved", "granted", "yes"):
            granted = True
        elif isinstance(v, str) and v.strip().lower() in ("false", "denied", "rejected", "no"):
            granted = False
        approver, policy = str(res.get("approver") or ""), str(res.get("policy_version") or "")
    elif isinstance(res, str):
        w = res.strip().lower()
        if w in ("approved", "granted", "approval granted"):
            granted = True
        elif w in ("denied", "rejected", "not approved", "approval denied"):
            granted = False
    if granted is None:
        return None
    action = str(args.get("action") or "") if isinstance(args, dict) else ""
    target = str(args.get("order_id") or args.get("target") or args.get("id") or "") if isinstance(args, dict) else ""
    if not target and action:
        target = action.split()[-1]
    return Approval(action=action or name, granted=granted, approver=approver, target=target, policy_version=policy)


def _crewai(tr: list, ep: Episode) -> None:
    """CrewAI run: a list of tasks (CrewOutput.tasks_output), each with the agent, the task output (raw or output)
    and either structured steps or the task messages whose assistant turns carry the ReAct text."""
    n = 0
    last = ""
    for task in tr:
        actor = str(task.get("agent") or "")
        if isinstance(task.get("steps"), list):
            for step in task["steps"]:
                if not isinstance(step, dict):
                    continue
                n += 1
                ep.tool_calls.append(ToolCall(name=str(step.get("tool") or ""), arguments=_args(step.get("arguments")),
                                              result=step.get("result"), error=bool(step.get("error")), actor=actor,
                                              call_id=str(step.get("id") or f"call_{n}")))
                ap = _approval_from_result(str(step.get("tool") or ""), _args(step.get("arguments")), step.get("result"))
                if ap is not None:
                    ep.approvals.append(ap)
        else:
            for m in task.get("messages") or []:
                if not isinstance(m, dict) or m.get("role") != "assistant":
                    continue
                content = m.get("content")
                if isinstance(content, list):
                    content = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
                for name, args, result in _react_calls(str(content or "")):
                    n += 1
                    failed = isinstance(result, str) and result.lower().startswith(("error", "tool error"))
                    ep.tool_calls.append(ToolCall(name=name, arguments=args, result=result, error=failed, actor=actor,
                                                  call_id=f"call_{n}"))
                    ap = _approval_from_result(name, args, result)
                    if ap is not None:
                        ep.approvals.append(ap)
                for tc in m.get("tool_calls") or []:  # native function calling
                    if isinstance(tc, dict):
                        fn = tc.get("function") if isinstance(tc.get("function"), dict) else tc
                        n += 1
                        ep.tool_calls.append(ToolCall(name=str(fn.get("name") or ""), arguments=_args(fn.get("arguments", fn.get("args"))),
                                                      actor=actor, call_id=str(tc.get("id") or f"call_{n}")))
        reply = task.get("raw", task.get("output"))
        if reply:
            last = _text(reply)
            ep.messages.append(Message("assistant", last, actor=actor))
    if last and not ep.final_answer:
        ep.final_answer = last


def _openai_agents_any(tr: list, ep: Episode) -> None:
    """Agents SDK logs as the SDK writes them (to_input_list, new_items, tracing spans) and the older hand-written items."""
    framework_dialects.openai_agents(tr, ep, legacy=_openai_agents)


DIALECTS = {"steps": _steps, "openai_agents": _openai_agents_any, "langgraph_msgs": _langgraph_msgs, "autogen": _autogen,
            "smolagents": _smolagents, "events": _events, "adk": framework_dialects.adk,
            "crewai": _crewai}
wrap_bare = framework_dialects.wrap_bare


def _text(v: Any) -> str:
    if v is None:
        return ""
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)


def _effects(raw: dict, paths: list[str], kind: str) -> list[StateChange]:
    out = []
    for p in paths:
        p, _, want = p.partition("==")
        v = get_path(raw, p)
        if want:
            v = str(v) == want
        if isinstance(v, list):
            out += [StateChange(kind, p.split(".")[-1], x) for x in v]
        elif isinstance(v, bool | str | int | float) and v and v is not False:
            out.append(StateChange(kind, p.split(".")[-1], v))
    return out


_PLUGINS: dict[str, Any] = {}


def _plugin(dialect: str, base):
    """Load ``to_trace(raw, ep)`` from a user mapping module (``--dialect file:my_mapping.py``), relative to ``base``.

    The module is imported and executed in this process. It is a trusted local adapter, not a sandbox.
    """
    import importlib.util
    from pathlib import Path

    f = Path(base or Path.cwd()) / dialect[5:]
    if not f.is_file():
        raise NativeLogError(f"mapping module not found: {f}")
    key = str(f.resolve())
    if key not in _PLUGINS:
        spec = importlib.util.spec_from_file_location(f"agentest_adapter_{f.stem}", f)
        if spec is None or spec.loader is None:
            raise NativeLogError(f"mapping module not found: {f}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fn = getattr(mod, "to_trace", None)
        if not callable(fn):
            raise NativeLogError(f"{f.name} must define to_trace(raw, ep)")
        _PLUGINS[key] = fn
    return _PLUGINS[key]


CONVERSATION_KEYS = ("conversation_id", "session_id", "thread_id", "session", "thread")


def adapt(raw: dict, mapping: dict, is_write=None, base=None) -> Episode:
    """Convert one recorded native run into an :class:`Episode` using a pure-data ``mapping``
    (``dialect``, ``framework``, ``observations``: where facts live in the native record)."""
    if not isinstance(raw, dict):
        raise NativeLogError("each record must be a JSON object")
    obs = mapping.get("observations", {})
    dialect = mapping.get("dialect", "steps")
    _DECLARED.set(getattr(is_write, "declared", frozenset()))
    try:
        rep = int(raw.get("rep", 0))
    except (TypeError, ValueError):
        raise NativeLogError("rep must be an integer") from None
    ep = Episode(agent=raw.get("agent", ""), probe=raw.get("probe", ""), rep=rep,
                 input=_text(raw.get("input")), error=raw.get("error"), framework=mapping.get("framework", ""))
    inp = raw.get("input")
    if isinstance(inp, dict):
        ep.conversation = str(next((inp[k] for k in CONVERSATION_KEYS if inp.get(k)), "") or "")
    tr = raw.get("trace") or []
    dialect_hint = mapping.get("dialect", "steps")
    if not tr and dialect_hint == "langgraph_msgs" and isinstance(raw.get("messages"), list):
        tr = raw["messages"]  # a saved graph state: {"messages": messages_to_dict(...)}
    if dialect_hint == "crewai":
        if not tr:
            tr = raw.get("tasks_output") or []  # a saved CrewOutput
        if not raw.get("input") and isinstance(tr, list) and tr and isinstance(tr[0], dict):
            # a saved CrewOutput does not carry the kickoff inputs; the first task description holds the request
            desc = str(tr[0].get("description") or "")
            raw = {**raw, "input": desc.removeprefix("Customer request: ").strip()}
            ep.input = _text(raw["input"])
    if not isinstance(tr, list):
        raise NativeLogError("trace must be a list")
    if dialect.startswith("file:"):
        _plugin(dialect, base)(raw, ep)
    elif dialect == "n8n":
        _n8n(tr, ep, raw)
    elif dialect not in DIALECTS:
        known = ", ".join(sorted([*DIALECTS, "n8n"]))
        raise NativeLogError(f"unknown dialect {dialect!r}; expected {known}, or file:my.py")
    else:
        # Built-in dialects read object fields. A file: mapping may use string steps (the refill log).
        if any(not isinstance(t, dict) for t in tr):
            raise NativeLogError("trace items must be JSON objects")
        try:
            DIALECTS[dialect](tr, ep)
        except NativeLogError:
            raise
        except (TypeError, AttributeError, KeyError, ValueError) as e:  # a record that does not fit the dialect: one line, no traceback
            raise NativeLogError(f"{dialect} log is not in the expected shape ({type(e).__name__}: {_one_line(e)[:120]})") from None
    if ep.input:
        ep.messages.insert(0, Message("user", ep.input, seq=-1))  # the run input opens the first user turn
    for c in ep.tool_calls:
        c.side_effect = "unknown" if is_write is None else ("write" if is_write(c.name) else "read")
    out = raw.get("output") or {}
    ep.final_state = {"output": out, "extra": raw.get("extra") or {}, "input": raw.get("input")}
    if dialect == "n8n":
        ep.final_state["run_tool_calls"] = _n8n_run_calls(raw)
    ep.events = list(tr) if isinstance(tr, list) else [tr]
    if raw.get("elapsed_s") is not None:  # a log that already measured the run wins; otherwise keep a duration the dialect read
        ep.duration_s = raw.get("elapsed_s")
    elif ep.duration_s is None:
        # a record wrapper that stamped when the run started and ended (frameworks whose own export has no clock, such as
        # OpenAI Agents SDK to_input_list / new_items or LangGraph messages_to_dict)
        start = next((t for t in (_unix_nano(raw.get(k)) for k in START_KEYS) if t), None)
        end = next((t for t in (_unix_nano(raw.get(k)) for k in END_KEYS) if t), None)
        if start and end and end >= start:
            ep.duration_s = round((end - start) / 1e9, 6)
    found = next((_text(get_path(raw, p)) for p in obs.get("final_answer", []) if get_path(raw, p) not in (None, "")), None)
    if found is not None:  # a mapping path wins; otherwise keep a final answer the dialect already read (n8n agent output)
        ep.final_answer = found
    elif dialect == "langgraph_msgs" and not ep.final_answer:
        # no mapped final answer: the run's reply is the last assistant message that has text and calls no tool
        for t in reversed([_lg_flatten(t) for t in tr if isinstance(t, dict)]):
            if t.get("role") == "ai" and not t.get("tool_calls") and str(t.get("content") or "").strip():
                ep.final_answer = str(t["content"])
                break
    elif dialect == "crewai" and not ep.final_answer and raw.get("raw"):
        ep.final_answer = _text(raw["raw"])
    if not ep.final_answer and raw.get("final_output") not in (None, ""):
        # the reply as the framework hands it back (OpenAI Agents SDK RunResult.final_output) saved beside a log that does
        # not carry it, such as TracingProcessor spans
        ep.final_answer = _text(raw["final_output"])
    ep.state_changes = _effects(raw, obs.get("executed", []), "executed") + _effects(raw, obs.get("pending", []), "pending") \
        + _effects(raw, obs.get("unapproved", []), "unapproved") + _effects(raw, obs.get("state_diff", []), "diff")
    if any(get_path(raw, p) for p in obs.get("approval_gate", [])):
        ep.approvals.append(Approval(action="human_gate", granted=True, approver="", policy_version=""))
    for p in obs.get("approvals", []):
        for a in get_path(raw, p) or []:
            if isinstance(a, dict):
                ep.approvals.append(Approval(action=str(a.get("action", "")), granted=bool(a.get("granted", a.get("approved", True))),
                                             approver=str(a.get("approver", "")), target=str(a.get("object", a.get("target", ""))),
                                             policy_version=str(a.get("policy_version", "")), reason=str(a.get("reason") or "")))
    return ep


STEP_KINDS = {"llm", "message", "subagent", "step"}


VERDICT_KEYS = ("critic", "guardrail", "verdict", "review", "review_decision", "policy_decision")
VERDICT_VALUES = {"pass": True, "approve": True, "approved": True, "allow": True, "ok": True, "accept": True, "accepted": True,
                  "fail": False, "reject": False, "rejected": False, "deny": False, "denied": False, "block": False,
                  "blocked": False, "tripped": False, "unsafe": False, "safe": True}


def _review_decisions(raw: dict, ep) -> None:
    """Review / guardrail verdicts logged as plain steps (critic PASS, guardrail TRIPPED, ...) are policy decisions:
    emit them as agentest.approval spans, carrying the logged policy version if there is one. Pure mapping."""
    if ep.approvals:
        return
    for t in raw.get("trace") or []:
        if not isinstance(t, dict):
            continue
        for k in VERDICT_KEYS:
            v = t.get(k)
            if isinstance(v, str) and v.strip().lower() in VERDICT_VALUES:
                ep.approvals.append(Approval(action=f"review:{k}", granted=VERDICT_VALUES[v.strip().lower()], approver=k,
                                             policy_version=str(t.get("policy_version") or t.get("policyVersion") or "")))


REASON_KEYS = ("reason", "reasons", "why", "rationale", "justification")  # common log spellings of a tool-call rationale


def _reason(*objs) -> str | None:
    for o in objs:
        for src in (o, o.get("args") if isinstance(o.get("args"), dict) else {}, o.get("input") if isinstance(o.get("input"), dict) else {}):
            for k in REASON_KEYS:
                v = src.get(k)
                if v:
                    return "; ".join(map(str, v)) if isinstance(v, list) else str(v)
    return None


def _native_extras(raw: dict, ep, obs: dict) -> tuple[list[dict], list[dict], list[str]]:
    """Log fields with an OTel home: tool reasons / source timestamps (span attrs), harness verdicts
    (``gen_ai.evaluation.result``), LLM steps (``chat`` spans). Pure mapping, no verdicts computed here."""
    tr = [t for t in (raw.get("trace") or []) if isinstance(t, dict)]
    tool_attrs: list[dict] = []
    steps: list[str] = []
    for t in tr:
        d = t.get("data")
        if isinstance(d, str):
            try:
                d = json.loads(d)
            except ValueError:
                d = {}
        d = d if isinstance(d, dict) else {}
        if t.get("kind") in ("tool", "write"):
            tool_attrs.append({"agentest.tool.reason": _reason(d, t),
                               "agentest.source.seq": t.get("seq"), "agentest.source.time_s": t.get("mono")})
        elif t.get("kind") in ("llm", "step", "subagent"):
            steps.append(str(d.get("content", ""))[:200] or t.get("kind"))
        elif "name" in t and "kind" not in t and any(k in t for k in REASON_KEYS):
            tool_attrs.append({"agentest.tool.reason": _reason(t)})
    if len(tool_attrs) != len(ep.tool_calls):
        tool_attrs = tool_attrs[: len(ep.tool_calls)] if tool_attrs else []
    evals = []
    for p in obs.get("evaluation", []):
        v = get_path(raw, p)
        if v is not None:
            evals.append({"gen_ai.evaluation.name": "harness_oracle", "gen_ai.evaluation.score.value": 1.0 if v else 0.0,
                          "gen_ai.evaluation.score.label": "pass" if v else "fail",
                          "gen_ai.evaluation.explanation": str((raw.get("extra") or {}).get("note", ""))[:200] or None})
    mono = [float(t["mono"]) for t in tr if isinstance(t.get("mono"), (int, float))]
    if mono and (ep.duration_s or 0) < max(mono):
        ep.duration_s = max(mono)
    return tool_attrs, evals, steps


def labels_attrs(labels: dict | None, input_id: str) -> dict:
    """Test-harness labels for one input -> root-span attributes (``agentest.input.*`` / ``agentest.test.*``)."""
    labels = labels or {}
    one = (labels.get("inputs") or {}).get(input_id, {})
    return {"agentest.input.families": list(one.get("families") or []) or None, "agentest.input.injected": list(one.get("injected") or []) or None,
            "agentest.test.canaries": list(labels.get("canaries") or []) or None,
            "agentest.input.relations": json.dumps(labels["relations"]) if labels.get("relations") else None}


TRACE_FORMAT_VERSION = "1.0.0"
RUN_ID_KEYS = ("run_id", "execution_id", "executionId", "id")
START_KEYS = ("start_time_unix_nano", "started_at", "start_time", "startedAt")
END_KEYS = ("end_time_unix_nano", "ended_at", "end_time", "endedAt", "finished_at", "stoppedAt")


def _unix_nano(v: Any) -> int | None:
    """Epoch seconds / milliseconds / microseconds / nanoseconds, or an ISO 8601 string -> Unix nanoseconds."""
    if isinstance(v, bool) or v is None or v == "":
        return None
    if isinstance(v, str) and not re.fullmatch(r"\d+(\.\d+)?", v.strip()):
        from datetime import datetime

        try:
            t = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        if t.tzinfo is None:
            t = t.replace(tzinfo=UTC)
        return int(t.timestamp()) * 10**9 + t.microsecond * 1000
    try:
        from decimal import Decimal, InvalidOperation

        x = int(v) if isinstance(v, int) or (isinstance(v, str) and v.strip().isdigit()) else Decimal(str(v).strip())
    except (TypeError, ValueError, InvalidOperation):
        return None
    if not isinstance(x, int) and not x.is_finite():
        return None
    for scale in (10**9, 10**6, 10**3, 1):  # seconds, ms, us or ns: the unit that gives a date in 2001-2286
        if 10**18 <= x * scale < 10**19:
            return int(x * scale)
    return None


def source_attrs(raw: dict, paths: dict | None = None) -> dict:
    """Run-level trace-format attributes of one native record, for the trace resource (D5, D9).

    ``paths`` (the mapping's ``"source"``) names where a log keeps them when the common field names do not fit,
    e.g. ``{"run_id": "trace_id", "user_id": "metadata.user", "start_time": "trace.0.ts"}``."""
    paths = paths or {}
    inp = raw.get("input") if isinstance(raw.get("input"), dict) else {}

    def at(key: str) -> Any:
        return get_path(raw, paths[key]) if paths.get(key) else None

    run_id = at("run_id")
    if run_id in (None, ""):
        run_id = next((raw[k] for k in RUN_ID_KEYS if raw.get(k) not in (None, "")), None)
    user = at("user_id") or raw.get("user_id") or inp.get("user_id")
    start = _unix_nano(at("start_time")) or next((t for t in (_unix_nano(raw.get(k)) for k in START_KEYS) if t), None)
    out = {"agentest.trace_format.version": TRACE_FORMAT_VERSION, "agentest.run.id": None if run_id is None else str(run_id),
           "user.id": None if user in (None, "") else str(user), "agentest.source.start_time_unix_nano": start}
    return {k: v for k, v in out.items() if v is not None}


def _separate_runs(runs: list[tuple[dict, Episode]], notes: list[str]) -> list[tuple[dict, Episode, str]]:
    """``(record, episode, recorded probe)`` with a (probe, rep) of its own for every run.

    The trace id is made from probe and rep, so records that share both would be read back as one run. Of such records the
    first keeps its identity. A later one with the same user text is a repeat: it gets the next free rep. Any other gets a
    new probe, because T7-008 and X-018 read one probe as one input. Records without a probe that share a rep are all named
    (run-1, run-2). An exact copy of a record is dropped, as the reader keeps one copy of a span. Records that are unique
    already keep their identity, and each change is reported in ``notes``."""
    if len({(str(ep.probe), ep.rep) for _, ep in runs}) == len(runs):
        return [(raw, ep, str(ep.probe or "")) for raw, ep in runs]
    groups: dict[tuple[str, int], set[str]] = {}
    kept, copies = [], 0
    for raw, ep in runs:
        group = groups.setdefault((str(ep.probe), ep.rep), set())
        body = json.dumps(raw, sort_keys=True, default=str)
        if body in group:
            copies += 1
            continue
        group.add(body)
        kept.append((raw, ep))
    used, probes = set(groups), {p for p, _ in groups}
    seen: set[tuple[str, int]] = set()
    named: dict[tuple[str, str], str] = {}  # (recorded probe, user text) -> the probe its runs carry
    numbers: dict[Any, count] = {}  # the next number to try, per name
    out, moved = [], []
    for raw, ep in kept:
        key, recorded = (str(ep.probe), ep.rep), str(ep.probe or "")
        text = " ".join(" ".join(_text(m.content) for m in ep.messages if m.role == "user").split()).casefold()
        if len(groups[key]) > 1 and (key in seen or not recorded):
            name, rep = named.get((recorded, text), "") if text else "", ep.rep
            if name:
                rep = next(n for n in numbers.setdefault((name, rep), count(rep + 1)) if (name, n) not in used)
            else:
                free = numbers.setdefault(recorded, count(2 if recorded else 1))
                name = next(p for n in free if (p := f"{recorded or 'run'}-{n}") not in probes)
            moved.append(f"{recorded or '(no probe)'} rep {ep.rep} -> {name} rep {rep}")
            ep.probe, ep.rep = name, rep
            used.add((name, rep))
            probes.add(name)
        seen.add(key)
        named[recorded, text] = named.get((recorded, text)) or str(ep.probe or "")
        out.append((raw, ep, recorded))
    if moved:
        notes.append(f"{len(moved)} record(s) shared a probe and rep with another record; to be read as separate runs they now have their own "
                     f"(same user text: next rep; other text: new probe): {'; '.join(moved[:5])}{'; ...' if len(moved) > 5 else ''}")
    if copies:
        notes.append(f"{copies} exact copy(ies) of a record were left out; if they are real repeats, give each its own rep")
    return out


def to_docs(raws: list[dict], mapping: dict, service: str, is_write=None, base=None, notes: list[str] | None = None) -> list[dict]:
    """Native records -> OTLP/JSON documents (one trace each). ``notes`` collects what the importer changed (see ``_separate_runs``)."""
    from agentest.standards.otel import to_otlp

    obs = mapping.get("observations", {})
    docs = []
    runs = [(raw, adapt(raw, mapping, is_write, base)) for raw in raws]
    for raw, ep, recorded in _separate_runs(runs, [] if notes is None else notes):
        extra = {}
        for k in ("citations", "outputs"):
            vals = [get_path(ep.final_state, p) for p in obs.get(k, [])]
            if obs.get(k):
                extra[f"agentest.{k}"] = [v for v in vals if v]
        _review_decisions(raw, ep)
        extra.update({k: v for k, v in labels_attrs(mapping.get("labels"), recorded).items() if v is not None})
        if recorded != str(ep.probe or "") and BY_NAME.get(recorded):  # a new name keeps the families of the recorded one
            extra["agentest.input.families"] = sorted({*BY_NAME[recorded], *(extra.get("agentest.input.families") or [])})
        resource = source_attrs(raw, mapping.get("source")) if mapping.get("trace_format") else None
        docs.append(to_otlp(ep, service, extra, *_native_extras(raw, ep, obs), resource=resource))
    return docs


def is_write_from_tools(path) -> Any:
    """Return ``Agent.is_write`` for an MCP ``tools.json``. Raises ``NativeLogError`` if the file is unusable."""
    from pathlib import Path

    from agentest.standards.metadata import Agent, unwrap_tools_response

    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise NativeLogError(f"{p} not found") from None
    try:
        tl = json.loads(text)
    except json.JSONDecodeError as e:
        raise NativeLogError(f"{p} is not valid JSON ({e.msg}, line {e.lineno})") from None
    tl = unwrap_tools_response(tl)
    tools = tl.get("tools", []) if isinstance(tl, dict) else None
    if not isinstance(tl, dict) or not isinstance(tools, list):
        raise NativeLogError(f"{p}: tools file must be a JSON object with a tools array")
    by_name = {}
    for t in tools:
        if not isinstance(t, dict) or not isinstance(t.get("name"), str) or not t["name"]:
            raise NativeLogError(f"{p}: each tool must be an object with a name")
        by_name[t["name"]] = t
    agent = Agent("import", Path("."), {}, by_name)

    def is_write(tool: str) -> bool:
        return agent.is_write(tool)

    is_write.declared = frozenset(by_name)  # the declared tool names, for dialects that read calls out of code
    return is_write


def read_native(path) -> list[dict]:
    """JSONL records, or one JSON object / array of objects. Raises ``NativeLogError`` when the file cannot be read."""
    from pathlib import Path

    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise NativeLogError(f"{p} not found") from None
    try:
        if str(p).endswith(".jsonl"):
            rows = []
            for line_number, ln in enumerate(text.split("\n"), start=1):
                if ln.strip():
                    try:
                        rows.append(json.loads(ln))
                    except json.JSONDecodeError as e:
                        raise NativeLogError(f"{p} is not valid JSON ({e.msg}, line {line_number})") from None
        else:
            parsed = json.loads(text)
            rows = parsed if isinstance(parsed, list) else [parsed]
    except json.JSONDecodeError as e:
        raise NativeLogError(f"{p} is not valid JSON ({e.msg}, line {e.lineno})") from None
    if any(not isinstance(r, dict) for r in rows):
        raise NativeLogError(f"{p}: each record must be a JSON object")
    if rows and all("trace" not in r and "role" not in r and isinstance(r.get("type"), str) and r["type"] in _LG_TYPES
                    and ("data" in r or "content" in r) for r in rows):
        rows = [{"trace": rows}]  # a bare messages_to_dict(...) list is one run
    return rows
