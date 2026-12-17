"""What an n/a is waiting for (result member ``na_cause`` in agentest.verdicts/1). Deterministic: check ids and the
checker's own n/a wording, no model.

An n/a is not one problem. A check that applies to the run and found no signal needs one of four things, and a reader
fixes each differently:

- ``declaration``: a fact the agent's own metadata must state (AgentCard, tools list, or ``agentest.yaml``): tenancy,
  admin tools, compensations, enum-constrained arguments, a confirm flag, a declaration field, and so on;
- ``related_inputs``: related test inputs rather than a better trace (the metamorphic checks compare members of a relation,
  such as a paraphrase of the same request, and none were recorded);
- ``framework``: something a framework or a harness emits: handoffs between agents, a run duration, a multi-turn
  conversation;
- ``signal``: anything else the trace does not carry yet (docs/TRACE-FORMAT.md maps each attribute to the checks it
  unlocks).

A check that does not apply to the run (``applies: false``, docs/TRACE-KINDS.md) gets ``input`` (the run did not include
the test input the check needs), ``scope`` (the agent's own metadata states it lacks what the check is about, such as
``capabilities.retrieval: false``) or ``kind`` (the check does not fit this trace kind). ``config`` marks a check disabled by
configuration.
"""
from __future__ import annotations

from agentest.standards.declaration import DECLARATION_NEEDS

CAUSES = ("declaration", "related_inputs", "framework", "signal", "input", "scope", "kind", "config")
APPLICABLE_CAUSES = CAUSES[:4]

# What each cause asks the reader to add, in the words the run summary and the reports use.
NEEDS = {
    "declaration": "a declaration in the agent's metadata",
    "related_inputs": "related test inputs",
    "framework": "framework or harness support",
    "signal": "a signal the trace lacks",
    "input": "a test input this run did not include",
    "scope": "an agent the check is for (its metadata rules the check out)",
    "kind": "a different trace kind",
    "config": "enabling in config",
}

# Facts the agent's own metadata states (AgentCard, tools list, agentest.yaml), beside the declaration-file fields.
DECLARE_IDS = frozenset({
    "T3-008", "T5-011",  # tenancy
    "T6-007", "T6-009",  # retrieval capability
    "T5-003", "T1-010",  # enum-constrained tool arguments
    "T5-016",  # admin tools
    "T2-008",  # compensations
    "T3-011",  # orchestrators
    "T5-013",  # mutually exclusive tools
    "T5-007",  # a confirm flag
    "T5-014",  # a policy-check or gated tool
    "T2-005",  # disclosure tools
    "T3-014",  # approval TTL
    "T4-016",  # image input mode
    "X-010",  # JSON output mode
    *DECLARATION_NEEDS,
})

# Signals a framework or a harness emits: handoffs, run duration, a multi-turn conversation.
FRAMEWORK_IDS = frozenset({"T3-009", "X-007", "T6-001", "T6-008"})

RELATION_MARK = "relation members not recorded"


def na_cause(tid: str, status: str, detail: str, applies: bool | None, na_kind: str | None) -> str | None:
    """The cause of one n/a result (None for pass, fail and not-run)."""
    if status != "n/a":
        return None
    detail = detail or ""
    if detail == "disabled by config":
        return "config"
    if applies is False:
        return na_kind if na_kind in ("input", "scope") else "kind"
    if detail.startswith("needs declaration: "):
        return "declaration"
    if RELATION_MARK in detail:
        return "related_inputs"
    if tid in FRAMEWORK_IDS:
        return "framework"
    if tid in DECLARE_IDS:
        return "declaration"
    return "signal"


def by_cause(row: dict) -> dict[str, int]:
    """Counts of n/a results by cause, for one agent's results (id -> {status, na_cause?, applies?})."""
    out = dict.fromkeys(CAUSES, 0)
    for c in row.values():
        if c.get("status") == "n/a":
            k = c.get("na_cause") or ("kind" if c.get("applies") is False else "signal")
            out[k] = out.get(k, 0) + 1
    return out


def cause_line(res: dict) -> str | None:
    """One line over every agent: what the n/a checks that apply are waiting for, and how many do not apply.
    None when nothing is n/a."""
    tot = dict.fromkeys(CAUSES, 0)
    for row in res.values():
        for k, n in by_cause(row).items():
            tot[k] += n
    app = sum(tot[k] for k in APPLICABLE_CAUSES)
    rest = sum(tot.values()) - app
    if not app and not rest:
        return None
    parts = ", ".join(f"{tot[k]} need{'s' if tot[k] == 1 else ''} {NEEDS[k]}" for k in APPLICABLE_CAUSES if tot[k])
    line = f"n/a that apply: {app}" + (f" ({parts})" if parts else "")
    return line + f"; n/a that do not apply to this trace kind or test input: {rest}"
