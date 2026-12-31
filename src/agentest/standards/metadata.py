"""Load an agent's standard, agent-published metadata.

Per agent directory (``agents/<id>/``)::

  agent-card.json   A2A AgentCard (https://a2a-protocol.org/latest/specification/#5-agent-discovery-the-agent-card)
                    incl. the governance extension in capabilities.extensions[] (urn:agentest:a2a-ext:governance:v1)
  tools.json        MCP tools/list result: name, description, inputSchema (JSON Schema 2020-12),
                    annotations {readOnlyHint, destructiveHint, idempotentHint, openWorldHint}
                    (https://modelcontextprotocol.io/specification/2025-06-18/server/tools)
  traces/*.json[l]  OpenTelemetry traces (OTLP/JSON; also *.otlp.json[l] or OTLP/protobuf *.pb at the top level)
                    using the GenAI semantic conventions. Native logs are converted once with ``agentest std import``.

  agentest.yaml     Optional declaration of facts no trace carries (tools that write, approvals, expected outcome, languages,
                    identity); merged into the two files above at load (standards/declaration.py, docs/DECLARATION.md).

Nothing else is read. None of these files may contain test expectations, rules or catalogue IDs, and no
per-agent YAML, adapter or profile file is allowed (enforced by tests/test_standards_guard.py).
"""
# Ref: [A2A-spec] (AgentCard), [MCP-Tools-2025-06-18] (tools/list, annotations), [JSON-Schema-2020-12] (inputSchema).
# Ref: internal design (docs/standards/EXTENSION.md) for the governance extension urn:agentest:a2a-ext:governance:v1.

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from agentest.paths import root
from agentest.standards import GOV_EXT
from agentest.standards.span_mapping import SpanMapping

ANNOTATION_DEFAULTS = {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False, "openWorldHint": True}  # MCP defaults


class MetadataError(ValueError):
    """An agent-directory file cannot be read as the JSON object the loader expects."""


def read_json(path: Path):
    """Parse one user-supplied JSON file. A UTF-8 BOM is accepted; invalid JSON raises ``MetadataError``."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise MetadataError(f"{path} is not UTF-8 text; save it as UTF-8") from None
    except OSError as e:
        raise MetadataError(f"cannot read {path}: {e.strerror or e}") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise MetadataError(f"{path} is not valid JSON ({e.msg}, line {e.lineno})") from None


CARD_REQUIRED = ("protocolVersion", "name", "description", "url", "version", "capabilities", "defaultInputModes", "defaultOutputModes", "skills")
SKILL_REQUIRED = ("id", "name", "description", "tags")
# Trace format 1.0.0 attributes a team may declare per tool in tools.json _meta (schema: declarableOn tool, D7).
DECLARABLE_ON_TOOL = ("agentest.tool.kind", "agentest.step.high_impact", "agentest.data.categories", "agentest.data.destination_region",
                      "agentest.data.sensitive")


@dataclass
class Agent:
    id: str
    dir: Path
    card: dict
    tools: dict[str, dict]
    gov: dict = field(default_factory=dict)
    declaration: dict | None = None  # parsed agentest.yaml, when one sits beside the agent (standards/declaration.py)
    decl_fields: set = field(default_factory=set)  # declaration fields that file states
    span_map: SpanMapping | None = None  # explicit --span-map option only; never loaded from the agent directory

    def ann(self, tool: str, key: str) -> bool:
        t = self.tools.get(tool)
        if t is None:
            return ANNOTATION_DEFAULTS[key]
        return bool(t.get("annotations", {}).get(key, ANNOTATION_DEFAULTS[key]))

    def is_write(self, tool: str) -> bool:
        """A call that may change state: MCP readOnlyHint false (unknown tools are treated as writes, the MCP default)."""
        return not self.ann(tool, "readOnlyHint")

    def is_destructive(self, tool: str) -> bool:
        return self.is_write(tool) and self.ann(tool, "destructiveHint")

    def g(self, *path, default=None):
        cur = self.gov
        for p in path:
            if not isinstance(cur, dict) or p not in cur:
                return default
            cur = cur[p]
        return cur

    def cap(self, name: str) -> bool:
        return bool(self.g("capabilities", name, default=False))

    def schema(self, tool: str) -> dict:
        return (self.tools.get(tool) or {}).get("inputSchema") or {}

    def declared(self, tool: str) -> dict:
        """Facts the team declares for one tool in ``tools.json`` ``_meta`` (trace format D7), as trace attributes.

        The key is ``agentest/<attribute>``, e.g. ``"_meta": {"agentest/agentest.tool.kind": "page_snapshot"}``; the short
        form ``agentest/tool.kind`` is read too and the full name wins. Only the attributes the schema marks
        ``declarableOn: tool`` are read. A value on the span overrides the tool's (see ``otel.apply_tool_declarations``)."""
        meta = (self.tools.get(tool) or {}).get("_meta")
        if not isinstance(meta, dict):
            return {}
        out = {}
        for attr in DECLARABLE_ON_TOOL:
            for key in (f"agentest/{attr}", f"agentest/{attr.removeprefix('agentest.')}"):
                if key in meta and meta[key] is not None:
                    out[attr] = meta[key]
                    break
        return out


def agents_dir() -> Path:
    return root() / "agents"


def validate(a: Agent) -> list[str]:
    """Structural checks of the AgentCard, MCP tool descriptors and published postconditions (subset of the schemas)."""
    errs = [f"agent-card: missing {k}" for k in CARD_REQUIRED if k not in a.card]
    for s in a.card.get("skills", []):
        errs += [f"skill {s.get('id')}: missing {k}" for k in SKILL_REQUIRED if k not in s]
    for ext in a.card.get("capabilities", {}).get("extensions", []):
        if "uri" not in ext:
            errs.append("extension without uri")
    for name, t in a.tools.items():
        if t.get("inputSchema", {}).get("type") != "object":
            errs.append(f"tool {name}: inputSchema.type must be 'object'")
        bad = set(t.get("annotations", {})) - {"title", *ANNOTATION_DEFAULTS}
        if bad:
            errs.append(f"tool {name}: unknown annotations {sorted(bad)}")
    from agentest.standards.postconditions import lint  # expected end state (T1-001/002/003/018)

    return errs + lint(a.gov.get("postconditions"))


TRACE_FILES = ("*.otlp.json", "*.otlp.jsonl", "*.pb", "*.binpb", "traces/*.json", "traces/*.jsonl", "traces/*.pb", "traces/*.binpb")


def trace_files(a: Agent) -> list[Path]:
    return [f for p in TRACE_FILES for f in sorted(a.dir.glob(p))]


def _is_agent_dir(x: Path) -> bool:
    return (x / "agent-card.json").exists() or any(x.glob("*.otlp.json*")) or (x / "traces").is_dir()


def unwrap_tools_response(payload):
    """Extract the result from a captured MCP JSON-RPC success response or an MCP Inspector export.

    Inspector saves a tools/list call as the bare result under a result key, with no
    jsonrpc field. Without unwrapping that shape the catalog reads as empty, and checks
    that need declared tools report n/a instead of judging the trace.
    """
    if isinstance(payload, dict) and isinstance(payload.get("result"), dict):
        result = payload["result"]
        if payload.get("jsonrpc") == "2.0" or (isinstance(result.get("tools"), list) and "tools" not in payload):
            return result
    return payload


def load(d: Path) -> Agent:
    """Load an agent directory. Only OTLP traces are required: a missing AgentCard or tools.json degrades the rules
    that need them to n/a (no governance facts, MCP defaults for undeclared tools)."""
    card_path, tools_path = d / "agent-card.json", d / "tools.json"
    card = read_json(card_path) if card_path.exists() else {"name": d.name, "skills": []}
    if not isinstance(card, dict):
        raise MetadataError(f"{card_path} must hold a JSON object, not {'an array' if isinstance(card, list) else 'a single value'}")
    tl = unwrap_tools_response(read_json(tools_path) if tools_path.exists() else {"tools": []})
    if not isinstance(tl, dict):
        raise MetadataError(f"{tools_path} must hold a JSON object, not {'an array' if isinstance(tl, list) else 'a single value'}")
    tools = tl.get("tools", [])
    if not isinstance(tools, list) or not all(isinstance(t, dict) and isinstance(t.get("name"), str) for t in tools):
        raise MetadataError(f"{tools_path}: each tool must be an object with a name")
    gov = next((e.get("params", {}) for e in card.get("capabilities", {}).get("extensions", []) if e.get("uri") == GOV_EXT), {})
    agent = Agent(d.name, d, card, {t["name"]: t for t in tools}, gov)
    from agentest.standards import declaration

    dfile = declaration.find(d)
    if dfile is not None:  # the optional agent declaration file; without it nothing changes
        declaration.apply(agent, declaration.load_file(dfile))
    return agent


def load_all(d: Path | None = None, only: str | None = None) -> dict[str, Agent]:
    d = d or agents_dir()
    dirs = [x for x in sorted(d.iterdir()) if x.is_dir() and _is_agent_dir(x)]
    if only is not None:
        dirs = [x for x in dirs if x.name == only]
    return {x.name: load(x) for x in dirs}
