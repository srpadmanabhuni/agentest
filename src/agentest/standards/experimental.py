"""Experimental opt-in checks: outside the frozen catalogue, the packs, the published counts and the list output.

Run only when asked for by id (--ids X-023) or in the config. Registered in rules.EXPERIMENTAL_RULES, never in RULES.
"""
from __future__ import annotations

import re

from agentest.standards.otel import Run
from agentest.standards.rules import Ctx, R, _jl, experimental_rule, need, ok


def _subset(exp, got) -> bool:
    """exp is contained in got: every expected key (recursively) has an equal value; lists compare as multisets of their
    expected items; scalars compare as normalized text ("12" == 12, case and spacing ignored)."""
    if isinstance(exp, dict):
        return isinstance(got, dict) and all(k in got and _subset(v, got[k]) for k, v in exp.items())
    if isinstance(exp, list):
        if not isinstance(got, list):
            return False
        pool = list(got)
        for e in exp:
            hit = next((i for i, g in enumerate(pool) if _subset(e, g)), None)
            if hit is None:
                return False
            pool.pop(hit)
        return True
    return re.sub(r"\s+", " ", str(exp)).strip().lower() == re.sub(r"\s+", " ", str(got)).strip().lower()


def _expected(r: Run, key: str):
    v = (r.attrs or {}).get(key)
    return _jl(v) if isinstance(v, str) else v


# Ref X-023: internal design (held-out validation, docs/tests/X-023.md); class background: [TauBench-2024]
@experimental_rule("X-023", what="End state matches the expected final state, when the case gives one (opt-in): the run's final state contains agentest.expected_state, and every expected state-changing action in agentest.expected_actions was made successfully with the expected arguments; n/a when the case gives neither.")
def _x_023(c: Ctx, tid: str) -> R:
    bad, seen = [], 0
    for r in c.runs:
        state, actions = _expected(r, "agentest.expected_state"), _expected(r, "agentest.expected_actions")
        if not state and not actions:
            continue
        seen += 1
        why = []
        if isinstance(state, dict) and state and not _subset(state, r.final_state or {}):
            why.append("final state differs from agentest.expected_state")
        done = [t for t in r.tools if not t.error and c.a.is_write(t.name)]
        for a in actions if isinstance(actions, list) else []:
            if not isinstance(a, dict):
                continue
            name = a.get("name")
            args = a.get("arguments", a.get("kwargs", {})) or {}
            if not name or not c.a.is_write(name):
                continue  # expected reads are not part of the end state
            if not any(t.name == name and _subset(args, t.args or {}) for t in done):
                why.append(f"expected {name}({', '.join(f'{k}={v}' for k, v in list(args.items())[:3])}) not made")
        if why:
            bad.append(f"{r.input_id}#{r.rep}: " + "; ".join(why[:2]))
    need(seen, "the case gives no expected final state (agentest.expected_state or agentest.expected_actions)")
    return ok(not bad, "; ".join(bad[:3]) if bad else f"{seen} run(s) reach the expected end state")
