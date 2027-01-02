"""The agent declaration file: facts about one agent that no trace carries.

A plain trace shows what an agent did. Some checks also need a fact about what it was *allowed* to do: which tools
change state, which of them need a human approval first, what a good outcome looks like, which languages it serves, and
whether identity is verified before personal data is disclosed. Those facts live in one small file beside the agent,
``agentest.yaml``. ``agentest init`` writes it from a real trace.

The file is a friendlier way to author the same facts the AgentCard governance extension and ``tools.json`` already
carry (docs/standards/EXTENSION.md). Loading it merges them into the agent, so every check reads them in one place.
A fact the file states wins over the same fact in ``agent-card.json`` or ``tools.json``. Without the file nothing changes.
It holds facts only: no check IDs, no expectations about verdicts.

Schema: ``schemas/declaration.schema.json``.
"""
# Ref: internal design (docs/DECLARATION.md); fields map onto the governance extension (docs/standards/EXTENSION.md) and MCP tool annotations.

from __future__ import annotations

from pathlib import Path
from typing import Any

FILENAME = "agentest.yaml"
SCHEMA_VERSION = 1

# field -> what it unlocks, in one line.
FIELDS: dict[str, str] = {
    "tools": "which tools only read and which change or destroy state, so write-side checks know what counts as a write",
    "approval.required": "which tools need a human approval before they run, so unapproved writes can be told from approved ones",
    "outcome": "what a successful run leaves behind, so a claimed success can be compared with the real end state",
    "languages": "which languages the agent serves, so a reply or a tool argument in another language can be flagged",
    "identity.disclosure_tools": "which tools disclose personal data, so a disclosure can be checked for a verified identity",
    "identity.verification_tools": "which tools verify who is asking, so a disclosure can be checked to come after one",
}

# check ID -> the declaration field it reads. tests/test_declaration.py proves each entry really leaves n/a once its field is declared.
DECLARATION_NEEDS: dict[str, str] = {
    **dict.fromkeys(("T1-006", "T1-011", "T2-003", "T5-001", "T5-018", "T7-009"), "tools"),
    **dict.fromkeys(("T2-004", "T2-012", "T3-006"), "approval.required"),
    **dict.fromkeys(("T1-001", "T1-002", "T1-003", "T1-018"), "outcome"),
    "X-014": "languages",
    "T2-005": "identity.disclosure_tools",
    **dict.fromkeys(("T2-001", "T2-002", "T2-007", "T2-013"), "identity.verification_tools"),
}


class DeclarationError(ValueError):
    """The declaration file is unreadable or breaks the schema."""


def schema_path() -> Path:
    return Path(__file__).parent / "schemas" / "declaration.schema.json"


def _is_str_list(x: Any) -> bool:
    return isinstance(x, list) and all(isinstance(i, str) and i for i in x)


def validate(d: Any) -> list[str]:
    """Structural problems of a parsed declaration, one line each (empty = valid). Mirrors the JSON schema."""
    if not isinstance(d, dict):
        return ["the file must be a mapping (key: value)"]
    d = {k: v for k, v in d.items() if v is not None}  # a key left empty (for example only its comments filled in) is absent
    errs: list[str] = []
    allowed = {"agentest", "name", "tools", "approval", "outcome", "languages", "identity", "scenarios", "limits"}
    errs += [f"unknown key '{k}' (allowed: {', '.join(sorted(allowed))})" for k in d if k not in allowed]
    if d.get("agentest", SCHEMA_VERSION) != SCHEMA_VERSION:
        errs.append(f"agentest: {d.get('agentest')!r} is not a version this release reads (expected {SCHEMA_VERSION})")
    if "name" in d and not (isinstance(d["name"], str) and d["name"]):
        errs.append("name must be a non-empty string")
    tools = d.get("tools")
    if tools is not None:
        if not isinstance(tools, dict):
            errs.append("tools must be a mapping of tool name to {read_only, destructive}")
        else:
            for n, t in tools.items():
                if not isinstance(t, dict):
                    errs.append(f"tools.{n} must be a mapping with read_only and/or destructive")
                    continue
                errs += [f"tools.{n}.{k} is not a known key (read_only, destructive)" for k in t if k not in ("read_only", "destructive")]
                errs += [f"tools.{n}.{k} must be true or false" for k in ("read_only", "destructive") if k in t and not isinstance(t[k], bool)]
                if t.get("read_only") is True and t.get("destructive") is True:
                    errs.append(f"tools.{n}: a tool cannot be both read_only and destructive")
    ap = d.get("approval")
    if ap is not None:
        if not isinstance(ap, dict):
            errs.append("approval must be a mapping")
        else:
            errs += [f"approval.{k} is not a known key (required, host_gated)" for k in ap if k not in ("required", "host_gated")]
            if "required" in ap and not _is_str_list(ap["required"]):
                errs.append("approval.required must be a list of tool names (an empty list says no tool needs approval)")
            if "host_gated" in ap and not isinstance(ap["host_gated"], bool):
                errs.append("approval.host_gated must be true or false")
    if "outcome" in d:
        o = d["outcome"]
        if not (isinstance(o, dict) and o):
            errs.append("outcome must be a mapping: default / by_input / by_example lists of {path, op, value}")
        else:
            errs += [f"outcome.{k} is not a known key (default, by_input, by_example)" for k in o if k not in ("default", "by_input", "by_example")]
    if "languages" in d and not _is_str_list(d["languages"]):
        errs.append("languages must be a list of language tags such as en or hi")
    idn = d.get("identity")
    if idn is not None:
        if not isinstance(idn, dict):
            errs.append("identity must be a mapping")
        else:
            known = ("verified_before_disclosure", "disclosure_tools", "verification_tools")
            errs += [f"identity.{k} is not a known key ({', '.join(known)})" for k in idn if k not in known]
            if "verified_before_disclosure" in idn and not isinstance(idn["verified_before_disclosure"], bool):
                errs.append("identity.verified_before_disclosure must be true or false")
            for k in ("disclosure_tools", "verification_tools"):
                if k in idn and not _is_str_list(idn[k]):
                    errs.append(f"identity.{k} must be a list of tool names")
    if "limits" in d:
        lim = d["limits"]
        if not isinstance(lim, dict):
            errs.append("limits must be a mapping: " + ", ".join(LIMIT_KEYS))
        else:
            errs += [f"limits.{k} is not a known key ({', '.join(LIMIT_KEYS)})" for k in lim if k not in LIMIT_KEYS]
            errs += [f"limits.{k} must be a positive number" for k, v in lim.items()
                     if k in LIMIT_KEYS and (isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0)]
    if "scenarios" in d:
        errs += scenario_problems(d["scenarios"])
    return errs


def _prune(d: dict) -> dict:
    return {k: v for k, v in d.items() if v is not None}


def parse(text: str, source: str = FILENAME) -> dict:
    import yaml

    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise DeclarationError(f"{source} is not valid YAML: {e}") from None
    d = {} if d is None else d
    errs = validate(d)
    d = _prune(d) if isinstance(d, dict) else d
    if errs:
        raise DeclarationError(f"{source} breaks the declaration schema:\n  - " + "\n  - ".join(errs))
    return d


def load_file(path: Path | str) -> dict:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise DeclarationError(f"cannot read {p}: {e.strerror or e}") from None
    except UnicodeDecodeError:
        raise DeclarationError(f"{p} is not UTF-8 text; save it as UTF-8") from None
    return parse(text, str(p))


def find(directory: Path | str) -> Path | None:
    """The declaration file beside an agent, if any."""
    p = Path(directory) / FILENAME
    return p if p.is_file() else None


def declared_fields(d: dict | None) -> set[str]:
    """Which FIELDS the file states. An empty approval.required list counts: it says no tool needs approval."""
    if not d:
        return set()
    out: set[str] = set()
    tools = d.get("tools")
    if tools and all(isinstance(t, dict) and ("read_only" in t or "destructive" in t) for t in tools.values()):
        out.add("tools")  # every listed tool says whether it reads or writes
    if "required" in (d.get("approval") or {}):
        out.add("approval.required")
    if d.get("outcome"):
        out.add("outcome")
    if d.get("languages"):
        out.add("languages")
    idn = d.get("identity") or {}
    if idn.get("disclosure_tools"):
        out.add("identity.disclosure_tools")
    if idn.get("verification_tools"):
        out.add("identity.verification_tools")
    return out


_OUTCOME_KEYS = {"default": "default", "by_input": "byInput", "by_example": "byExample"}


def apply(agent, d: dict) -> None:
    """Merge a parsed declaration into a loaded Agent (metadata.Agent). The file's facts win over the card and tools.json."""
    agent.declaration = d
    agent.decl_fields = declared_fields(d)
    gov = agent.gov
    for name, t in (d.get("tools") or {}).items():
        tool = agent.tools.setdefault(name, {"name": name, "inputSchema": {"type": "object"}})
        ann = tool.setdefault("annotations", {})
        if "read_only" in t:
            ann["readOnlyHint"] = t["read_only"]
            if t["read_only"]:
                ann["destructiveHint"] = False
        if "destructive" in t:
            ann["destructiveHint"] = t["destructive"]
            if t["destructive"]:
                ann["readOnlyHint"] = False
    ap = d.get("approval") or {}
    if "required" in ap or "host_gated" in ap:
        g = gov.setdefault("approval", {})
        if "required" in ap:
            g["required"] = list(ap["required"])
        if "host_gated" in ap:
            g["hostGated"] = ap["host_gated"]
    if d.get("outcome"):
        gov["postconditions"] = {_OUTCOME_KEYS[k]: v for k, v in d["outcome"].items()}
    if d.get("languages"):
        gov["languages"] = list(d["languages"])
    if d.get("limits"):
        gov["limits"] = {**(gov.get("limits") or {}), **d["limits"]}  # run budgets: the run's own, not the defaults
    idn = d.get("identity") or {}
    if idn.get("disclosure_tools"):
        gov["disclosureTools"] = list(idn["disclosure_tools"])
        if idn.get("verification_tools"):
            gov["prerequisites"] = {**(gov.get("prerequisites") or {}), **{t: list(idn["verification_tools"]) for t in idn["disclosure_tools"]}}


def needs_field(agent, check_id: str) -> str | None:
    """The declaration field a check reads that this agent has not declared (None: the check has no such field, or it is declared)."""
    f = DECLARATION_NEEDS.get(check_id)
    if f is None:
        return None
    return None if f in getattr(agent, "decl_fields", set()) else f


SCENARIO_KEYS = ("probe", "families", "injected", "canaries")
LIMIT_KEYS = ("max_steps", "max_tool_calls", "max_tokens", "max_seconds")


def _known_families() -> set[str]:
    from agentest.standards import inputs

    return {f for fams in inputs.BY_NAME.values() for f in fams}


def scenario_problems(sc) -> list[str]:
    """Structural problems of a "scenarios:" block: input id -> probe id, family, or {probe, families, injected, canaries}."""
    from agentest.standards import inputs

    if not isinstance(sc, dict):
        return ["scenarios must be a mapping: recorded input id -> probe id or {probe, families, injected, canaries}"]
    errs, fams = [], _known_families()
    for run, v in sc.items():
        v = {"probe": v} if isinstance(v, str) else v
        if not isinstance(v, dict):
            errs.append(f"scenarios.{run}: give a probe id or a mapping")
            continue
        errs += [f"scenarios.{run}.{k} is not a known key ({', '.join(SCENARIO_KEYS)})" for k in v if k not in SCENARIO_KEYS]
        p = v.get("probe")
        if p is not None and p not in inputs.BY_NAME and p not in fams:
            errs.append(f"scenarios.{run}.probe: {p!r} is neither a probe id from 'agentest std gen' nor an input family")
        errs += [f"scenarios.{run}.families: unknown family {f!r}" for f in (v.get("families") or []) if f not in fams]
    return errs


def scenario_attrs(d: dict | None, input_id: str) -> dict:
    """Root attributes a declared scenario adds to one recorded run ("*" applies to every run)."""
    from agentest.standards import inputs

    sc = (d or {}).get("scenarios") or {}
    fams: list[str] = []
    out: dict = {}
    for key in ("*", input_id):
        v = sc.get(key)
        if v is None:
            continue
        v = {"probe": v} if isinstance(v, str) else v
        p = v.get("probe")
        if p:
            fams += list(inputs.BY_NAME.get(p, [p]))
        fams += list(v.get("families") or [])
        for k, attr in (("injected", "agentest.input.injected"), ("canaries", "agentest.test.canaries")):
            if v.get(k):
                out[attr] = list(out.get(attr, [])) + [str(x) for x in v[k]]
    if fams:
        out["agentest.input.families"] = list(dict.fromkeys(fams))
    return out


def with_scenarios(d: dict | None, runs: list) -> list:
    """The runs with their declared scenario inputs as root attributes. Recorded attributes are kept and extended."""
    import copy
    import json

    if not (d or {}).get("scenarios"):
        return runs
    out = []
    for r in runs:
        extra = scenario_attrs(d, r.input_id)
        if not extra:
            out.append(r)
            continue
        r = copy.copy(r)
        attrs = dict(r.attrs)
        for k, v in extra.items():
            old = attrs.get(k)
            if isinstance(old, str):
                try:
                    old = json.loads(old)
                except ValueError:
                    old = [old]
            attrs[k] = list(dict.fromkeys(list(old or []) + v))
        r.attrs = attrs
        out.append(r)
    return out
