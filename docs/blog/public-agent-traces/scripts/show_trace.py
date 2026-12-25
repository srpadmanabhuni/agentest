#!/usr/bin/env python3
"""Print a compact, readable view of one converted OTLP/JSON trace, in time order.

Tool calls show the tool name, its arguments and the start of its result; chat spans show the
assistant or user text. Usage: python scripts/show_trace.py traces/<run>.otlp.json [chars]
"""

import json
import sys


def av(v):
    if v is None:
        return None
    for k in ("stringValue", "boolValue", "doubleValue"):
        if k in v:
            return v[k]
    if "intValue" in v:
        return v["intValue"]
    if "arrayValue" in v:
        return [av(x) for x in v["arrayValue"].get("values", [])]
    if "kvlistValue" in v:
        return {x["key"]: av(x["value"]) for x in v["kvlistValue"].get("values", [])}
    return v


def spans(doc):
    out = []
    for rs in doc.get("resourceSpans", []):
        for ss in rs.get("scopeSpans", []):
            out.extend(ss.get("spans", []))
    out.sort(key=lambda s: (int(s.get("startTimeUnixNano", 0)), int(s.get("endTimeUnixNano", 0))))
    return out


def short(x, n):
    s = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
    s = (s or "").replace("\n", " ")
    return s if len(s) <= n else s[:n] + " ..."


def msgs(s):
    if not s:
        return ""
    try:
        m = json.loads(s)
    except Exception:
        return s
    parts = []
    for mm in m if isinstance(m, list) else [m]:
        if isinstance(mm, dict):
            c = mm.get("content")
            if c is None and "parts" in mm:
                c = " ".join(
                    (str(p.get("content", "")) if p.get("type", "text") == "text" else f"<{p.get('type')}:{p.get('name', '')} {json.dumps(p.get('arguments', ''))[:200]}>")
                    for p in mm["parts"]
                    if isinstance(p, dict)
                )
            if c:
                parts.append(f"{mm.get('role', '')}: {c}")
    return " | ".join(parts)


def main():
    path = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    doc = json.load(open(path))
    for i, s in enumerate(spans(doc)):
        a = {x["key"]: av(x["value"]) for x in s.get("attributes", [])}
        for e in s.get("events", []) or []:
            for x in e.get("attributes", []) or []:
                a.setdefault(x["key"], av(x["value"]))
        op = a.get("gen_ai.operation.name", "")
        name = s.get("name", "")
        if op == "execute_tool" or name.startswith("execute_tool") or "gen_ai.tool.name" in a:
            tool = a.get("gen_ai.tool.name") or name
            args = a.get("gen_ai.tool.call.arguments", a.get("tool.arguments", a.get("gen_ai.tool.arguments", "")))
            res = a.get("gen_ai.tool.call.result", a.get("tool.result", ""))
            print(f"[{i}] TOOL {tool}\n     args: {short(args, n)}\n     result: {short(res, n)}")
        elif op == "chat" or name == "chat":
            outp = msgs(a.get("gen_ai.output.messages"))
            inp = msgs(a.get("gen_ai.input.messages"))
            if outp:
                print(f"[{i}] CHAT out: {short(outp, n)}")
            elif inp:
                print(f"[{i}] CHAT in: {short(inp, n)}")
        else:
            io = msgs(a.get("gen_ai.output.messages"))
            print(f"[{i}] {name} {short(io, n) if io else ''}")


if __name__ == "__main__":
    main()
