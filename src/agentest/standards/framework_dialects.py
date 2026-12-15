"""Built-in import dialects for the logs that OpenAI Agents SDK and Google ADK write themselves.

``openai_agents`` reads, in one trace list, any of:

* ``result.to_input_list()`` items (Responses API shape): ``function_call`` / ``function_call_output`` /
  ``message``. A call to a handoff tool (``transfer_to_<agent>``) is a handoff, not a tool call; its output
  (``{"assistant": "<agent>"}``) names the agent that takes over, and later calls are attributed to it.
* ``result.new_items`` dumped as ``{"type": "tool_call_item", "agent": ..., "raw_item": {...}}`` (RunItems).
* spans exported by a ``TracingProcessor`` (``span.export()``: ``span_data.type`` ``function`` / ``handoff`` /
  ``agent``).
* the older hand-written shape (``tool_call_item`` with ``tool`` / ``args`` / ``agent``), unchanged.

``adk`` reads Google ADK session events (``event.model_dump(mode="json")``, camelCase or snake_case keys):
``content.parts[]`` ``text`` / ``functionCall`` / ``functionResponse``, ``author``, ``actions.transferToAgent``,
``errorCode`` / ``errorMessage``. ``transfer_to_agent`` is a handoff, not a tool call. Partial (streamed) and
thought parts are skipped.

Both dialects set the final answer to the last assistant text when the mapping names no ``final_answer`` path.
:func:``wrap_bare`` lets ``agentest std import`` take the SDK's own output file as it is: a bare JSON list of items
or events, or an ADK session dump (``{"events": [...]}``), becomes one run. Pure mapping: no framework code is
imported and no verdict is computed here.
"""
# Ref: [OpenAIAgents-SDK] (RunItem, to_input_list, tracing spans), [ADK-docs] (Event, Session). Target: [OTel-GenAI-semconv].

from __future__ import annotations

import json
from typing import Any

from agentest.standards.episode import Episode, Handoff, Message, ToolCall
from agentest.standards.otel import result_failed

SDK_TOOL_ERROR = "An error occurred while running the tool"  # the Agents SDK default failure_error_function text
HOSTED_CALLS = {"web_search_call": "web_search", "file_search_call": "file_search", "computer_call": "computer",
                "code_interpreter_call": "code_interpreter", "image_generation_call": "image_generation",
                "local_shell_call": "local_shell", "mcp_call": None}


def _args(x: Any) -> dict:
    if isinstance(x, dict):
        return x
    if isinstance(x, str) and x.strip():
        try:
            v = json.loads(x)
        except json.JSONDecodeError:
            return {"raw": x}
        return v if isinstance(v, dict) else {"value": v}
    return {} if x is None else {"value": x}


def _parse(x: Any) -> Any:
    if isinstance(x, str):
        try:
            return json.loads(x)
        except json.JSONDecodeError:
            return x
    return x


def _msg_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(str(p.get("text", "")) for p in content
                       if isinstance(p, dict) and p.get("type") in ("output_text", "text", "input_text", None))
    return ""


def _failed(out: Any) -> bool:
    if isinstance(out, str) and out.startswith(SDK_TOOL_ERROR):
        return True
    return result_failed(out)


class _OA:
    def __init__(self, ep: Episode):
        self.ep, self.actor, self.by_id = ep, "", {}
        self.handoff_ids: dict[str, str] = {}
        self.seen_user = False

    def handoff(self, src: str, dst: str) -> None:
        src = src or self.ep.agent  # to_input_list does not name the starting agent: the run's own name stands in
        if dst and not (self.ep.handoffs and (self.ep.handoffs[-1].source, self.ep.handoffs[-1].target) == (src, dst)):
            self.ep.handoffs.append(Handoff(src, dst))
        if dst:
            self.actor = dst

    def call(self, raw: dict, actor: str) -> None:
        name, cid = str(raw.get("name") or ""), str(raw.get("call_id") or raw.get("id") or "")
        if name.startswith("transfer_to_"):  # the SDK's default handoff tool name
            self.handoff_ids[cid] = actor
            return
        c = ToolCall(name=name, arguments=_args(raw.get("arguments")), actor=actor, call_id=cid)
        self.ep.tool_calls.append(c)
        if cid:
            self.by_id[cid] = c

    def output(self, cid: str, out: Any) -> None:
        if cid in self.handoff_ids:
            dst = _parse(out)
            dst = dst.get("assistant", "") if isinstance(dst, dict) else ""
            self.handoff(self.handoff_ids.pop(cid), str(dst))
            return
        c = self.by_id.get(cid) or next((x for x in reversed(self.ep.tool_calls) if x.result is None and not x.error), None)
        if c is not None:
            c.result, c.error = out, _failed(out)

    def hosted(self, raw: dict, actor: str) -> None:
        ty = raw.get("type")
        name = HOSTED_CALLS.get(ty) or str(raw.get("name") or ty)
        args = _args(raw.get("arguments")) if "arguments" in raw else _args(raw.get("action"))
        c = ToolCall(name=name, arguments=args, actor=actor, call_id=str(raw.get("call_id") or raw.get("id") or ""),
                     result=raw.get("output") if "output" in raw else raw.get("results"))
        c.error = bool(raw.get("error")) or raw.get("status") == "failed"
        self.ep.tool_calls.append(c)

    def user(self, text: str) -> None:
        """A later user turn; the first one is the run input, which the importer already adds."""
        if self.seen_user and text.strip():
            self.ep.messages.append(Message("user", text))
        self.seen_user = True

    def say(self, text: str, actor: str) -> None:
        if text.strip():
            self.ep.messages.append(Message("assistant", text, actor=actor))


def _iso_ns(v: Any) -> int | None:
    from datetime import datetime
    if not isinstance(v, str) or not v:
        return None
    try:
        return int(datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp() * 1e9)
    except ValueError:
        return None


def _secs_ns(v: Any) -> int | None:
    return int(float(v) * 1e9) if isinstance(v, int | float) and not isinstance(v, bool) else None


def _duration(ep: Episode, starts: list[int | None], ends: list[int | None]) -> None:
    s, e = [x for x in starts if x], [x for x in ends if x]
    if s and e and ep.duration_s is None and max(e) >= min(s):
        ep.duration_s = round((max(e) - min(s)) / 1e9, 6)


def _spans(items: list[dict], st: _OA) -> None:
    """Spans exported by an Agents SDK TracingProcessor, in start order; the agent span above a call is its actor."""
    spans = sorted((s for s in items if isinstance(s.get("span_data"), dict)), key=lambda s: str(s.get("started_at") or ""))
    parent = {s.get("id"): s.get("parent_id") for s in spans}
    named = {s.get("id"): s["span_data"].get("name", "") for s in spans if s["span_data"].get("type") == "agent"}

    def agent_of(sid: Any) -> str:  # the nearest agent span above (turn and other custom spans sit in between)
        for _ in range(64):
            if sid is None or sid in named:
                break
            sid = parent.get(sid)
        return named.get(sid, "")

    agents = {s.get("id"): agent_of(s.get("parent_id")) for s in spans}
    for s in spans:
        d = s["span_data"]
        ty = d.get("type")
        if ty == "function":
            c = ToolCall(name=str(d.get("name", "")), arguments=_args(d.get("input")), actor=agents.get(s.get("id"), ""),
                         result=d.get("output"), call_id=str(s.get("id") or ""),
                         start_ns=_iso_ns(s.get("started_at")), end_ns=_iso_ns(s.get("ended_at")))
            c.error = bool(s.get("error")) or _failed(d.get("output"))
            st.ep.tool_calls.append(c)
        elif ty == "handoff":
            st.handoff(str(d.get("from_agent") or ""), str(d.get("to_agent") or ""))
        elif ty == "response" and isinstance(d.get("output"), list):  # spans exported with the model output kept
            for o in d["output"]:
                if isinstance(o, dict) and o.get("type") == "message":
                    st.say(_msg_text(o.get("content")), agents.get(s.get("id"), ""))
    _duration(st.ep, [_iso_ns(s.get("started_at")) for s in spans], [_iso_ns(s.get("ended_at")) for s in spans])


def _legacy_item(t: dict) -> bool:
    """The older hand-written item shape: tool_call_item with tool/args, tool_call_output_item, handoff_output_item with to."""
    ty = t.get("type")
    if "raw_item" in t or ty not in ("tool_call_item", "tool_call_output_item", "handoff_output_item"):
        return False
    return "tool" in t or "to" in t or ty == "tool_call_output_item"


def openai_agents(tr: list, ep: Episode, legacy=None) -> None:
    if any("span_data" in t for t in tr):
        _spans(tr, _OA(ep))
        _final(ep)
        return
    st = _OA(ep)
    for t in tr:
        if _legacy_item(t):
            if legacy is not None:  # the older shape keeps its own reader, item by item, so verdicts do not change
                legacy([t], ep)
            continue
        ty = t.get("type")
        raw = t["raw_item"] if isinstance(t.get("raw_item"), dict) else t
        actor = str(t.get("agent") or st.actor) if "raw_item" in t else st.actor
        rty = raw.get("type")
        if ty == "handoff_output_item" and t.get("target_agent"):
            st.handoff_ids.pop(str(raw.get("call_id") or ""), None)
            st.handoff(str(t.get("source_agent") or actor), str(t["target_agent"]))
        elif ty == "handoff_call_item":
            st.handoff_ids[str(raw.get("call_id") or raw.get("id") or "")] = actor
        elif rty == "function_call":
            st.call(raw, actor)
        elif rty == "function_call_output":
            st.output(str(raw.get("call_id") or ""), t.get("output", raw.get("output")) if "raw_item" in t else raw.get("output"))
        elif rty in HOSTED_CALLS:
            st.hosted(raw, actor)
        elif raw.get("role") == "assistant" and rty in ("message", None):
            st.say(_msg_text(raw.get("content")), actor)
        elif raw.get("role") == "user" and rty in ("message", None):
            st.user(_msg_text(raw.get("content")))
    _final(ep)


def _get(d: dict, camel: str, snake: str) -> Any:
    v = d.get(camel)
    return d.get(snake) if v is None else v


def adk(tr: list, ep: Episode) -> None:
    pending: dict[str, ToolCall] = {}
    transfers: set[str] = set()
    stamps: list[int | None] = []
    seen_user = False
    for e in tr:
        if e.get("partial"):
            continue
        author = str(e.get("author") or "")
        ts = _secs_ns(e.get("timestamp"))
        stamps.append(ts)
        actions = e.get("actions") or {}
        parts = (e.get("content") or {}).get("parts") or []
        err = _get(e, "errorCode", "error_code")
        for p in parts if isinstance(parts, list) else []:
            if not isinstance(p, dict) or p.get("thought"):
                continue
            fc, fr = _get(p, "functionCall", "function_call"), _get(p, "functionResponse", "function_response")
            if isinstance(fc, dict):
                name, cid = str(fc.get("name") or ""), str(fc.get("id") or "")
                if name == "transfer_to_agent":
                    transfers.add(cid)
                    continue
                c = ToolCall(name=name, arguments=fc.get("args") or {}, actor=author, call_id=cid, start_ns=ts)
                ep.tool_calls.append(c)
                pending[cid or name] = c
            elif isinstance(fr, dict):
                cid, name = str(fr.get("id") or ""), str(fr.get("name") or "")
                if cid in transfers or name == "transfer_to_agent":
                    continue
                c = pending.pop(cid, None) if cid else None
                if c is None:
                    c = pending.pop(name, None) or next((x for x in ep.tool_calls if x.name == name and x.result is None and not x.error), None)
                if c is not None:
                    c.result = fr.get("response")
                    c.end_ns = ts if c.start_ns is not None and ts is not None and ts >= c.start_ns else None
                    if c.end_ns is None:
                        c.start_ns = None
                    c.error = bool(err) or result_failed(c.result)
            elif isinstance(p.get("text"), str) and p["text"].strip() and author == "user":
                if seen_user:  # a later user turn; the first one is the run input, which the importer already adds
                    ep.messages.append(Message("user", p["text"]))
                seen_user = True
            elif isinstance(p.get("text"), str) and author != "" and p["text"].strip():
                ep.messages.append(Message("assistant", p["text"], actor=author))
        dst = _get(actions, "transferToAgent", "transfer_to_agent")
        if dst:
            ep.handoffs.append(Handoff(author, str(dst)))
        if err and not parts:
            ep.error = ep.error or str(_get(e, "errorMessage", "error_message") or err)
    _duration(ep, stamps, stamps)
    _final(ep)


def _final(ep: Episode) -> None:
    if not ep.final_answer:
        last = next((m for m in reversed(ep.messages) if m.role == "assistant" and m.content.strip()), None)
        if last is not None:
            ep.final_answer = last.content


def _first_user_text(items: list) -> str:
    for t in items:
        if not isinstance(t, dict):
            continue
        if t.get("role") == "user" and t.get("type") in (None, "message"):
            return _msg_text(t.get("content"))
        if t.get("author") == "user":
            return "".join(str(p.get("text", "")) for p in ((t.get("content") or {}).get("parts") or []) if isinstance(p, dict))
    return ""


ITEM_KEYS = {"type", "role", "author", "span_data", "raw_item", "content"}


def wrap_bare(rows: list[dict], dialect: str, name: str = "run") -> list[dict]:
    """The SDK's own output file as runs: a bare item/event list becomes one run, and a dump with ``events``
    (an ADK session) or ``items`` but no ``trace`` becomes one run each. Other records are returned unchanged."""
    if dialect not in ("openai_agents", "adk") or not rows or any("trace" in r for r in rows):
        return rows
    if all("events" in r or "items" in r for r in rows):
        out = []
        for r in rows:
            items = (r.get("events") if "events" in r else r.get("items")) or []
            rec = {k: v for k, v in r.items() if k not in ("events", "items")}
            rec.setdefault("agent", r.get("appName") or r.get("app_name") or name)
            rec.setdefault("probe", str(r.get("id") or name))
            rec.setdefault("input", _first_user_text(items))
            rec["trace"] = items
            out.append(rec)
        return out
    if all(ITEM_KEYS & set(r) for r in rows) and not any("probe" in r for r in rows):
        return [{"agent": name, "probe": name, "rep": 0, "input": _first_user_text(rows), "trace": rows}]
    return rows
