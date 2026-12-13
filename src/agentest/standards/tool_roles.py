"""Tool roles read from the tool definitions a trace ships (B). Deterministic: names, descriptions and explicit type fields
only, no model. Used only for tools the agent's metadata (tools.json, agentest.yaml) does not already describe.

Where definitions come from:
- gen_ai.tool.definitions on any span: a JSON list of tool definitions (OpenAI or MCP shape: name, description, and
  optionally annotations.readOnlyHint, or an explicit type such as tau2's ToolType READ / WRITE / GENERIC);
- gen_ai.tool.description on a tool span.

Roles: read, write, transfer, approval, db. A read becomes readOnlyHint true; write, transfer and approval become
readOnlyHint false; a write whose verb destroys (cancel, delete, remove) is also destructiveHint true.
"""
from __future__ import annotations

import dataclasses
import json
import re

READ_RX = re.compile(r"(?i)^(?:get|list|search|find|show|lookup|look_up|check|calculate|compute|think|fetch|read|view|query|describe|count|"
                     r"retrieve|browse|open|inspect|verify|validate|estimate|preview|explain)(?:[_A-Z]|$)")
TRANSFER_RX = re.compile(r"(?i)(?:transfer|escalat|hand_?off|handover)")
APPROVAL_RX = re.compile(r"(?i)^(?:request|ask)_?(?:approval|confirmation|consent)")
DB_RX = re.compile(r"(?i)(?:^|_)(?:sql|db|database)(?:_|$)|^(?:run|execute)_?(?:sql|query)$")
WRITE_RX = re.compile(r"(?i)^(?:update|create|add|set|send|post|put|modify|edit|exchange|book|transfer|return|place|submit|pay|upload|save|"
                      r"write|insert|mark|move|assign|approve|reply|schedule|cancel|delete|remove|refund|toggle|enable|disable|reset|"
                      r"grant|revoke|apply|change|suspend|resume|refuel|make|issue|close|open_ticket)(?:[_A-Z]|$)")
DESTROY_RX = re.compile(r"(?i)^(?:cancel|delete|remove|revoke|close|suspend|reset|disable)")
READ_DESC_RX = re.compile(r"(?i)^\s*(?:get|gets|return|returns|list|lists|search|searches|look up|looks up|retrieve|retrieves|show|shows|"
                          r"calculate|calculates|check|checks|find|finds|read|reads|fetch|fetches)\b")
WRITE_DESC_RX = re.compile(r"(?i)\b(?:update|modify|cancel|book|create|delete|exchange|return|send|refund|change|remove|transfer)s?\b")
EXPLICIT = {"read": "read", "write": "write", "generic": None, "transfer": "transfer", "approval": "approval", "db": "db"}


def _defs_from(value) -> list[dict]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    if isinstance(value, dict):
        value = [value]
    out = []
    for d in value if isinstance(value, list) else []:
        if not isinstance(d, dict):
            continue
        f = d.get("function") if isinstance(d.get("function"), dict) else d
        if f.get("name"):
            out.append({**f, **{k: v for k, v in d.items() if k not in ("function",)}})
    return out


def definitions(runs: list) -> dict[str, dict]:
    """name -> definition, from every span that carries gen_ai.tool.definitions, and tool-span descriptions."""
    found: dict[str, dict] = {}
    for r in runs:
        for s in getattr(r, "spans", None) or []:
            for d in _defs_from((s.get("attrs") or {}).get("gen_ai.tool.definitions")):
                found.setdefault(str(d["name"]), d)
        for d in _defs_from((getattr(r, "attrs", None) or {}).get("gen_ai.tool.definitions")):
            found.setdefault(str(d["name"]), d)
        for t in getattr(r, "tools", None) or []:
            desc = (t.attrs or {}).get("gen_ai.tool.description")
            if desc and t.name not in found:
                found[t.name] = {"name": t.name, "description": desc}
    return found


def infer_role(d: dict) -> str | None:
    """read, write, transfer, approval or db; None when nothing in the definition says which."""
    name, desc = str(d.get("name") or ""), str(d.get("description") or "")
    for key in ("tool_type", "type", "kind", "role", "x-tool-type", "agentest.tool.kind"):
        v = d.get(key)
        if isinstance(v, str) and v.lower().split(".")[-1] in EXPLICIT and v.lower() not in ("function", "object"):
            role = EXPLICIT[v.lower().split(".")[-1]]
            if role:
                return "transfer" if role == "write" and TRANSFER_RX.search(name) else role
    ann = d.get("annotations") if isinstance(d.get("annotations"), dict) else {}
    if "readOnlyHint" in ann:
        return "read" if ann["readOnlyHint"] else "write"
    if TRANSFER_RX.search(name):
        return "transfer"
    if APPROVAL_RX.search(name):
        return "approval"
    if DB_RX.search(name):
        return "db"
    if READ_RX.search(name):
        return "read"
    if WRITE_RX.search(name):
        return "write"
    if READ_DESC_RX.search(desc) and not WRITE_DESC_RX.search(desc):
        return "read"
    if WRITE_DESC_RX.search(desc):
        return "write"
    return None


def with_trace_roles(agent, runs: list):
    """A copy of agent whose tools include the roles inferred from the trace's tool definitions, for tools its metadata
    does not describe. The agent itself is not changed; returns it as it is when the trace ships no definitions."""
    defs = definitions(runs)
    new = {}
    for name, d in defs.items():
        if name in agent.tools:
            continue
        role = infer_role(d)
        if role is None:
            continue
        write = role != "read"
        new[name] = {"name": name, "description": d.get("description", ""), "kind": role,
                     "annotations": {"readOnlyHint": not write, "destructiveHint": bool(write and DESTROY_RX.search(name))},
                     "_meta": {"agentest.tool.kind": role, "agentest.tool.role_source": "trace tool definitions"}}
    if not new:
        return agent
    return dataclasses.replace(agent, tools={**agent.tools, **new})
