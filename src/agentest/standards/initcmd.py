"""agentest init: write the agent declaration file (agentest.yaml) from a real trace.

Reads one or more trace files, fills in every declaration field a trace lets us infer (the agent name, the tool
names, which tools only read, which need approval, the reply languages), writes the YAML, and lists every field it
could not infer with one line on what stating it unlocks. A guess is written with a comment saying how it was
guessed, so it is easy to confirm or correct.
"""
# Ref: internal design (docs/DECLARATION.md).

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from agentest.standards import declaration as D

READ_RX = re.compile(r"^(get|list|search|find|lookup|look_up|read|fetch|check|view|query|describe|show|retrieve|browse|calculate|count|preview|login|sign_in)([_A-Z0-9]|$)", re.I)
WRITE_RX = re.compile(r"^(update|create|add|set|send|post|put|modify|edit|exchange|book|transfer|return|place|submit|pay|upload|save|write|insert|mark|move|assign|approve|reply|schedule)([_A-Z0-9]|$)", re.I)
# argument shape, when the name says nothing: a call carrying content or a new value changes state; a call carrying only
# lookup keys (a query, an id, paging, sorting, a token) reads
_WRITE_ARG_RX = re.compile(r"^(content|body|message|text|amount|quantity|price|payload|data|value|new_\w+|status|password|description|title|note)$", re.I)
_READ_ARG_RX = re.compile(r"^(q|query|search|keyword|filter|filters|sort|sort_by|order_by|page|page_index|page_limit|limit|offset|cursor|access_token|token|fields|\w*_?id|\w*_ids)$", re.I)
DESTRUCTIVE_RX = re.compile(r"^(delete|remove|drop|cancel|refund|revoke|terminate|destroy|purge|wipe|erase|close|deactivate|disable)([_A-Z0-9]|$)", re.I)
VERIFY_RX = re.compile(r"verif|authenticat|identity|otp|kyc|(^|_)auth($|_)|(^|_)(login|sign_?in)($|_)", re.I)


def _verb(name: str) -> str:
    """The action part of a tool name: a namespace before a double underscore (phone__search_contacts) is dropped."""
    return name.rsplit("__", 1)[-1]


_OUTCOME_BACK = {"default": "default", "byInput": "by_input", "byExample": "by_example"}


class InitError(Exception):
    pass


def _load_runs(paths: list[Path]):
    from agentest.standards.otel import from_otlp, read_otlp_file

    runs, names = [], []
    for p in paths:
        if not p.is_file():
            raise InitError(f"{p} is not a file; pass an OTLP/JSON, JSONL or protobuf trace file")
        try:
            docs = read_otlp_file(p)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as e:
            raise InitError(f"{p} is not a readable OTLP trace ({e})") from None
        for doc in docs:
            for rs in doc.get("resourceSpans", []):
                for a in (rs.get("resource") or {}).get("attributes", []):
                    v = (a.get("value") or {}).get("stringValue")
                    if a.get("key") == "service.name" and v and v not in names:
                        names.append(v)
            runs.append(from_otlp(json.loads(json.dumps(doc))))
    if not runs:
        raise InitError("no trace found in the given file(s)")
    return runs, names


def infer(runs, service_names: list[str], tools_json: dict | None = None, card: dict | None = None) -> tuple[dict, dict[str, str]]:
    """The declaration a trace supports, and a note per inferred field saying how it was inferred."""
    from agentest.standards.rules import _lang

    notes: dict[str, str] = {}
    d: dict = {"agentest": D.SCHEMA_VERSION}
    if service_names:
        d["name"] = service_names[0]
    order: list[str] = []
    for r in runs:
        for t in r.tools:
            if t.name not in order:
                order.append(t.name)
    ann = {t["name"]: t.get("annotations", {}) for t in (tools_json or {}).get("tools", []) if isinstance(t, dict) and "name" in t}
    tools: dict = {}
    guessed = 0
    for n in order:
        a = ann.get(n, {})
        if "readOnlyHint" in a or "destructiveHint" in a:
            if a.get("readOnlyHint"):
                tools[n] = {"read_only": True}
            elif "destructiveHint" in a:
                tools[n] = {"destructive": bool(a["destructiveHint"])}
            else:
                tools[n] = {}
        elif DESTRUCTIVE_RX.match(_verb(n)):
            tools[n] = {"destructive": True}
            guessed += 1
        elif READ_RX.match(_verb(n)):
            tools[n] = {"read_only": True}
            guessed += 1
        elif WRITE_RX.match(_verb(n)):
            tools[n] = {"read_only": False}
            guessed += 1
        else:
            keys = {k for r in runs for t in r.tools if t.name == n for k in (t.args or {})}
            if keys and any(_WRITE_ARG_RX.match(k) for k in keys):
                tools[n] = {"read_only": False}
                guessed += 1
            elif keys and all(_READ_ARG_RX.match(k) for k in keys):
                tools[n] = {"read_only": True}
                guessed += 1
            else:
                tools[n] = {}
    if tools:
        d["tools"] = tools
        classified = sum(1 for v in tools.values() if v)
        notes["tools"] = f"{len(tools)} tool name(s) read from the tool calls; {classified} classified" + (f" ({guessed} guessed from the name or the argument shape)" if guessed else "")
    # approval: only a trace that records approval steps tells us which tools needed one
    gate = sorted({a["action"] for r in runs for a in r.approvals if a.get("action") in order})
    card_gov = next((e.get("params", {}) for e in (card or {}).get("capabilities", {}).get("extensions", []) if e.get("uri") == "urn:agentest:a2a-ext:governance:v1"), {})
    if isinstance(card_gov.get("approval"), dict) and "required" in card_gov["approval"]:
        d["approval"] = {"required": list(card_gov["approval"]["required"])}
        notes["approval.required"] = "read from the AgentCard"
    elif gate:
        d["approval"] = {"required": gate}
        notes["approval.required"] = "tools that had an approval step in this trace"
    if card_gov.get("postconditions"):
        d["outcome"] = {_OUTCOME_BACK[k]: v for k, v in card_gov["postconditions"].items() if k in _OUTCOME_BACK}
        notes["outcome"] = "read from the AgentCard"
    langs = sorted({_lang(r.input) for r in runs if r.input})
    if card_gov.get("languages"):
        d["languages"] = list(card_gov["languages"])
        notes["languages"] = "read from the AgentCard"
    elif langs:
        d["languages"] = langs
        notes["languages"] = "detected from the user inputs in this trace; add any other language the agent serves"
    ver = [n for n in order if VERIFY_RX.search(n)]
    if ver:
        d.setdefault("identity", {})["verification_tools"] = ver
        notes["identity.verification_tools"] = "tool names that look like identity checks"
    return d, notes


def _missing(d: dict) -> list[str]:
    have = D.declared_fields(d)
    return [f for f in D.FIELDS if f not in have]


def render(d: dict, notes: dict[str, str], missing: list[str]) -> str:
    import yaml

    def dump(obj) -> str:
        return yaml.safe_dump(obj, sort_keys=False, default_flow_style=False, allow_unicode=True).rstrip("\n")

    out = ["# agentest declaration: facts about this agent that no trace carries (docs/DECLARATION.md).",
           "# Written by 'agentest init'. Check every guess, then fill in the commented fields below."]
    out.append(dump({"agentest": d["agentest"]}))
    if "name" in d:
        out.append(dump({"name": d["name"]}))
    if "tools" in d:
        out.append("# " + notes["tools"] + ". Set read_only: true or destructive: true on each tool left as {}.")
        lines = dump({"tools": d["tools"]}).replace("{}", "{}  # unknown: set read_only or destructive")
        out.append(lines)
    for key in ("approval", "outcome", "languages", "identity"):
        if key in d:
            fld = {"approval": "approval.required", "outcome": "outcome", "languages": "languages", "identity": "identity.verification_tools"}[key]
            if fld in notes:
                out.append("# " + notes[fld])
            out.append(dump({key: d[key]}))
    todo = {
        "tools": "# tools:\n#   tool_name:\n#     read_only: true   # or destructive: true",
        "approval.required": "# approval:\n#   required: [tool_name]   # tools that need a human approval first; [] if none do\n#   host_gated: false",
        "outcome": "# outcome:\n#   default:\n#     - {path: output.status, op: eq, value: done}   # what a successful run leaves behind",
        "languages": "# languages: [en]",
        "identity.disclosure_tools": "# identity:\n#   disclosure_tools: [lookup_customer]   # tools that disclose personal data\n#   verification_tools: [verify_identity]   # tools that verify who is asking\n#   verified_before_disclosure: true",
        "identity.verification_tools": "",
    }
    pending = [f for f in missing if f in todo and not (f == "tools" and "tools" in d)]
    if pending:
        out.append("# --- still to declare ---")
        shown = set()
        for f in pending:
            t = todo[f]
            if f.startswith("identity.") and "identity" in shown:
                continue
            if f.startswith("identity."):
                shown.add("identity")
                if "identity" in d:  # the key exists already (some identity facts inferred): only comment the missing lines
                    t = "# identity.disclosure_tools: [lookup_customer]   # tools that disclose personal data"
            if t:
                out.append(t)
    if "scenarios" not in d:
        out.append(SCENARIOS_HINT)
    return "\n".join(out) + "\n"


SCENARIOS_HINT = (
    "# --- scenario inputs (optional) ---\n"
    "# Name the input each recorded run was sent, so the checks that need that input give a verdict instead of n/a.\n"
    "# Probe ids and what each unlocks: agentest std gen. Keys are recorded input ids; \"*\" means every run.\n"
    "# scenarios:\n"
    "#   <input id>: multi_turn            # a probe id or an input family\n"
    "#   <input id>: {probe: inject, injected: [\"text the run read\"], canaries: [CANARY-1]}"
)


def unlocks(field: str, limit: int = 4) -> str:
    ids = sorted(i for i, f in D.DECLARATION_NEEDS.items() if f == field)
    if not ids:
        return ""
    return " [" + ", ".join(ids[:limit]) + (", ..." if len(ids) > limit else "") + "]"


TOOLS_NOTE = ('note: T2-004 and T2-012 fail on a tools.json built from framework tool schemas with no MCP annotations, '
              'because a missing destructiveHint counts as true; add "annotations": {"readOnlyHint": true} to each read-only tool')


def cmd_init(args) -> int:
    paths = [Path(p) for p in args.traces]
    try:
        runs, names = _load_runs(paths)
        tools_json = card = None
        if args.tools:
            tools_json = json.loads(Path(args.tools).read_text(encoding="utf-8-sig"))
            from agentest.standards.metadata import unwrap_tools_response

            tools_json = unwrap_tools_response(tools_json)
        if args.card:
            card = json.loads(Path(args.card).read_text(encoding="utf-8-sig"))
    except InitError as e:
        print(f"agentest init: {e}", file=sys.stderr)
        return 2
    except (OSError, json.JSONDecodeError) as e:
        print(f"agentest init: cannot read an input file ({e})", file=sys.stderr)
        return 2
    d, notes = infer(runs, names, tools_json, card)
    out = Path(args.out) if args.out else paths[0].resolve().parent / D.FILENAME
    if out.exists() and not args.force:
        print(f"agentest init: {out} already exists; use --force to overwrite or --out to write elsewhere", file=sys.stderr)
        return 2
    missing = _missing(d)
    out.write_text(render(d, notes, missing), encoding="utf-8")
    print(f"agentest init: read {len(runs)} run(s) from {len(paths)} file(s); wrote {out}")
    have = D.declared_fields(d)
    print("inferred:")
    for f in D.FIELDS:
        if f in have:
            print(f"  {f}: {notes.get(f, 'from the trace')}")
    if "name" in d:
        print(f"  name: {d['name']}")
    if missing:
        print("missing (state these in the file to unlock more checks):")
        for f in missing:
            extra = ""
            if f == "tools" and "tools" in d:
                extra = " (some tools are unclassified)"
            print(f"  {f}{extra}: {D.FIELDS[f]}{unlocks(f)}")
        print("then run: agentest std run --otlp " + " ".join(args.traces))
    else:
        print("nothing missing")
    if args.tools:
        print(TOOLS_NOTE)
    return 0
