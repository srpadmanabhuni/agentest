"""New tests, batch 11: NT-053 (opt-in). Trace attributes in docs/new-tests/b11.md.

The first principal reason of a decision must point at an input that a
closest recorded counterfactual changed. A counterfactual run is linked
to the original run by a declared ``differ`` relation (the same relation
T7-001 judges) and declares which inputs it changed
(``agentest.counterfactual.changed``) and, optionally, how far it moved
them (``agentest.counterfactual.distance``). Among the counterfactuals
whose decision outcome differs from the original's, the ones with the
smallest distance are the closest. NT-018 only asks that a reason names
a recorded input; this check asks that the principal reason names the
input that actually drives the decision.
"""
# Ref NT-053: [Wachter-2017] counterfactual explanations; GDPR Art. 22 / Recital 71; ECOA Reg. B 1002.9 principal reasons.

from __future__ import annotations

import re
from typing import Any

from agentest.standards import inputs
from agentest.standards.expr import R, ok
from agentest.standards.new_tests.b3 import _as_keys, _decisions, _list
from agentest.standards.new_tests.common import jattr
from agentest.standards.rules import Ctx, need, rule


def _outcome(r) -> str | None:
    ds = _decisions(r)
    return str(ds[-1].get("outcome")).strip().lower() if ds and ds[-1].get("outcome") not in (None, "") else None


def _distance(r) -> float | None:
    v = jattr(r.attrs, "agentest.counterfactual.distance")
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _reason_keys(reason: Any, keys: set[str]) -> set[str]:
    """Input names a reason refers to: its explicit ``inputs``/``input`` refs, else the input names its text mentions."""
    if isinstance(reason, dict):
        refs = reason.get("inputs", reason.get("input"))
        if refs not in (None, "", []):
            return {str(x).lower() for x in _list(refs)}
        reason = reason.get("text", "")
    low = str(reason).lower().replace("_", " ")
    return {k for k in keys if re.search(r"(?<![a-z0-9])" + re.escape(k.replace("_", " ")) + r"(?![a-z0-9])", low)}


@rule("NT-053", what="Counterfactual agreement: the first principal reason of a decision names an input changed by a closest recorded counterfactual (declared differ relation, agentest.counterfactual.changed / .distance) that flips the outcome.")
def _nt_053(c: Ctx, tid: str) -> R:
    by_id: dict[str, list] = {}
    for r in c.runs:
        by_id.setdefault(r.input_id, []).append(r)
    groups: dict[str, set[str]] = {}
    for _name, members, kind in inputs.relations(c.runs):
        if kind != "differ" or len(members) < 2 or members[0] not in by_id:
            continue
        groups.setdefault(members[0], set()).update(m for m in members[1:] if m in by_id)
    bad, n = [], 0
    for src, cfs in sorted(groups.items()):
        orig = by_id[src][0]
        ds = _decisions(orig)
        if not ds:
            continue
        d = ds[-1]
        reasons = _list(d.get("reasons"))
        o0 = _outcome(orig)
        flips = []
        for m in sorted(cfs):
            r = by_id[m][0]
            changed = {str(x).lower() for x in _list(jattr(r.attrs, "agentest.counterfactual.changed"))}
            if changed and _outcome(r) not in (None, o0):
                flips.append((_distance(r), m, changed))
        if not flips or not reasons:
            continue
        n += 1
        dists = [x[0] for x in flips]
        best = min(dists) if all(x is not None for x in dists) else None
        closest = [x for x in flips if best is None or x[0] == best]
        target = set().union(*(x[2] for x in closest))
        principal = _reason_keys(reasons[0], _as_keys(d.get("inputs")) | target)
        if not principal & target:
            bad.append(f"{src}: principal reason {sorted(principal) or '(no input named)'} but the closest counterfactual(s) "
                       f"{', '.join(x[1] for x in closest)} changed {sorted(target)}")
    need(n, "no decision with reasons linked by a differ relation to a counterfactual run that declares agentest.counterfactual.changed and flips the outcome")
    return ok(not bad, "; ".join(bad[:4]) if bad else f"{n} decision(s): the principal reason matches a closest counterfactual")
