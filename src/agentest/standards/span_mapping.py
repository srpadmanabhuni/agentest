"""Data-only mappings from native OTLP span names/attributes to GenAI conventions.

Mappings are explicit inputs, never loaded from agent directories or executed as
Python. They describe evidence already recorded by the tracer; absent fields do
not create evidence. The bundled JSON schema also documents the file format.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

VERSION = "agentest.span-map/1"
OPERATIONS = ("invoke_agent", "execute_tool", "chat", "text_completion", "generate_content", "realtime_inference")
MESSAGES = ("gen_ai.input.messages", "gen_ai.output.messages")
PAYLOADS = ("gen_ai.tool.call.arguments", "gen_ai.tool.call.result")
TEXT_FIELDS = ("gen_ai.agent.name", "gen_ai.agent.id", "gen_ai.conversation.id", "gen_ai.tool.name",
               "gen_ai.tool.type", "gen_ai.tool.call.id", "error.type")
FIELDS = (*MESSAGES, *PAYLOADS, *TEXT_FIELDS)
OP = "gen_ai.operation.name"
_MISSING = object()


class SpanMappingError(ValueError):
    """The input mapping cannot be used."""


@dataclass(frozen=True)
class Field:
    source: tuple[str | int, ...]
    text: bool = False


@dataclass(frozen=True)
class SpanRule:
    name: str
    prefix: bool
    operation: str
    attributes: dict[str, Field]


@dataclass(frozen=True)
class SpanMapping:
    exact: dict[str, SpanRule]
    prefixes: tuple[SpanRule, ...]

    def find(self, name: str) -> SpanRule | None:
        return self.exact.get(name) or next((r for r in self.prefixes if name.startswith(r.name)), None)

    def attributes_for(self, name: str, raw: dict, normalized: dict) -> dict:
        """Return a copy only when adding canonical values, never replace existing GenAI evidence."""
        rule = self.find(name)
        if rule is None or (OP in normalized and normalized[OP] != rule.operation):
            return normalized

        additions = {}
        for target, field in rule.attributes.items():
            if target in normalized:
                continue
            source = _read(raw, field.source)
            value = _canonical(target, source, field.text)
            if value is not _MISSING:
                additions[target] = value
        # An unnamed native tool span cannot establish which tool ran. Don't
        # create an empty-name execute_tool call just from its span name.
        if rule.operation == "execute_tool" and not (normalized.get("gen_ai.tool.name") or additions.get("gen_ai.tool.name")):
            return normalized
        if OP not in normalized:
            additions[OP] = rule.operation
        return {**normalized, **additions} if additions else normalized


def _read(raw: dict, source: tuple[str | int, ...]) -> Any:
    """Traverse recorded attributes only: literal keys, nonnegative array indices and JSON-encoded containers."""
    v = raw.get(source[0], _MISSING)
    for key in source[1:]:
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except ValueError:
                return _MISSING
        if isinstance(v, dict) and isinstance(key, str):
            v = v.get(key, _MISSING)
        elif isinstance(v, list) and isinstance(key, int) and key < len(v):
            v = v[key]
        else:
            return _MISSING
    return v


def _canonical(target: str, value: Any, text: bool) -> Any:
    if value is _MISSING or value is None:
        return _MISSING
    if target in TEXT_FIELDS:
        return value if isinstance(value, str) and value else _MISSING
    if target in MESSAGES:
        if text:
            if not isinstance(value, str):
                return _MISSING
            role = "user" if target == MESSAGES[0] else "assistant"
            return json.dumps([{"role": role, "parts": [{"type": "text", "content": value}]}], ensure_ascii=False)
        # Default expects existing GenAI messages, not an arbitrary JSON object.
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except ValueError:
                return _MISSING
        if isinstance(value, list) and all(isinstance(m, dict) and isinstance(m.get("role"), str)
                                            and isinstance(m.get("parts"), list)
                                            and all(isinstance(p, dict) for p in m["parts"]) for m in value):
            return json.dumps(value, ensure_ascii=False)
        return _MISSING
    # OTLP structured argument and result values enter the regular GenAI
    # reader as JSON text. In particular a recorded false or zero stays present.
    if target in PAYLOADS:
        return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return _MISSING


def _error(source: str, path: str, message: str) -> None:
    raise SpanMappingError(f"{source}: {path} {message}")


def _object(value: Any, allowed: tuple[str, ...], source: str, path: str) -> dict:
    if not isinstance(value, dict):
        _error(source, path, "must be a mapping")
    if any(k not in allowed for k in value):
        _error(source, path, f"allows only {', '.join(allowed)}")
    return value


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def compile_mapping(data: Any, source: str = "span mapping") -> SpanMapping:
    """Validate the schema without adding a runtime JSON-Schema dependency.

    Duplicate selectors are rejected as a semantic constraint beyond the JSON
    Schema. Exact names win; otherwise the longest prefix wins independently
    of mapping-file order.
    """
    data = _object(data, ("version", "spans"), source, "mapping")
    if data.get("version") != VERSION:
        _error(source, "version", f"must be {VERSION}")
    rules = data.get("spans")
    if not isinstance(rules, list) or not rules:
        _error(source, "spans", "must be a nonempty list")
    exact, prefixes = {}, {}
    for index, rule in enumerate(rules):
        p = f"spans[{index}]"
        rule = _object(rule, ("match", "operation", "attributes"), source, p)
        match = _object(rule.get("match"), ("name", "prefix"), source, f"{p}.match")
        if len(match) != 1 or not _nonempty(next(iter(match.values()), None)):
            _error(source, f"{p}.match", "must have exactly one nonempty name or prefix")
        by, name = next(iter(match.items()))
        operation = rule.get("operation")
        if operation not in OPERATIONS:
            _error(source, f"{p}.operation", f"must be one of {', '.join(OPERATIONS)}")
        fields = _object(rule.get("attributes", {}), FIELDS, source, f"{p}.attributes")
        attributes = {}
        for target, config in fields.items():
            q = f"{p}.attributes.{target}"
            config = _object(config, ("source", "format"), source, q)
            path = config.get("source")
            if not isinstance(path, list) or not path or not _nonempty(path[0]) or not all(
                _nonempty(x) or (type(x) is int and x >= 0) for x in path[1:]
            ):
                _error(source, f"{q}.source", "must start with an attribute name followed by keys or nonnegative array indices")
            fmt = config.get("format", "value")
            if fmt not in ("value", "text") or (fmt == "text" and target not in MESSAGES):
                _error(source, f"{q}.format", "must be value (text is supported only on message attributes)")
            attributes[target] = Field(tuple(path), text=fmt == "text")
        selectors = exact if by == "name" else prefixes
        if name in selectors:
            _error(source, f"{p}.match", f"duplicates a {by} selector")
        selectors[name] = SpanRule(name, by == "prefix", operation, attributes)
    return SpanMapping(exact, tuple(sorted(prefixes.values(), key=lambda r: (-len(r.name), r.name))))


def load_mapping(path: Path | str) -> SpanMapping:
    """Read a UTF-8 YAML or JSON document, using only the safe, data-only YAML loader."""
    import yaml

    p = Path(path)
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        raise SpanMappingError(f"{p}: cannot read span mapping: {exc}") from None
    return compile_mapping(data, str(p))
