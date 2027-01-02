"""Experimental opt-in checks: outside the frozen catalogue, the packs, the published counts and the list output.

Run only when asked for by id (e.g. --ids X-023 or X-024) or in the config. Registered in rules.EXPERIMENTAL_RULES, never in RULES.
"""
from __future__ import annotations

import re
from collections import defaultdict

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


_LATS_SELECTION = "agentest.lats.selected_branch_span_id"
_LATS_EVALUATION = "agentest.lats.branch_evaluation"
_LATS_CRITERION = "agentest.lats.criterion"
_LATS_VERDICT = "agentest.lats.verdict"
_LATS_TOOL_RESULT = "gen_ai.tool.call.result"


def _lats_branch_result(r: Run) -> tuple[str | None, str]:
    """Resolve an explicitly selected span and its own evidence, never its sibling's."""
    roots = [s for s in r.spans if s.get("root")]
    # from_otlp marks only one root. Prefer parentless spans; in a partial
    # trace, fall back to spans whose parent was not recorded. Its choice
    # must not decide which branch evidence X-024 consumes.
    candidates = [s for s in r.spans if not s.get("parent")]
    if not candidates and roots:
        # The importer retains rollup IDs separately, so their children
        # must not be mistaken for spans with an unrecorded parent.
        ids = {s["id"] for s in (*r.spans, *r.rollups) if isinstance(s.get("id"), str)}
        candidates = [s for s in r.spans if isinstance(s.get("parent"), str) and s["parent"] not in ids]
    if len(candidates) != 1:
        return None, "run root cannot be uniquely resolved"
    root = candidates[0]
    if roots:
        if len(roots) != 1 or roots[0] is not root:
            return None, "run root cannot be uniquely resolved"
    # The importer chooses its root before discarding rollups. If the
    # marker disappeared with a rollup at the recorded run start, use the
    # unique retained parentless span. Do not infer an unmarked fragment.
    elif not any(rollup.get("t0") == r.t0 for rollup in r.rollups):
        return None, "run root cannot be uniquely resolved"
    root_id = root.get("id")
    root_attrs = root.get("attrs")
    selected = root_attrs.get(_LATS_SELECTION) if isinstance(root_attrs, dict) else None
    if not isinstance(selected, str) or not selected.strip():
        return None, "selected branch span reference is absent or invalid"
    if not isinstance(root_id, str) or not root_id or selected == root_id:
        return None, "selected branch must be a distinct non-root span"

    by_id: dict[str, list[dict]] = defaultdict(list)
    children: dict[str, list[dict]] = defaultdict(list)
    for span in r.spans:
        sid, parent = span.get("id"), span.get("parent")
        if isinstance(sid, str) and sid:
            by_id[sid].append(span)
        if isinstance(parent, str) and parent:
            children[parent].append(span)

    def unique(sid: str) -> dict | None:
        matches = by_id.get(sid, ())
        return matches[0] if len(matches) == 1 else None

    if unique(root_id) is not root:
        return None, "run root span ID is ambiguous"
    root_parent = root.get("parent")
    if isinstance(root_parent, str) and root_parent in by_id:
        return None, "run root has an in-run parent"
    branch = unique(selected)
    if branch is None or branch.get("op") == "execute_tool":
        return None, "selected branch span cannot be uniquely resolved as a branch"

    # Validate the selected branch's parent chain, without using scores, names or prose.
    ancestry = {selected}
    current = branch
    while current.get("parent") != root_id:
        parent = current.get("parent")
        if not isinstance(parent, str) or not parent or parent in ancestry:
            return None, "selected branch ancestry is missing or cyclic"
        ancestor = unique(parent)
        if ancestor is None:
            return None, "selected branch ancestry is unresolved or ambiguous"
        ancestry.add(parent)
        current = ancestor

    # Traverse only uniquely attributable descendants. Other branches cannot be
    # used to supply the selected branch with a tool result.
    pending = [selected]
    visited = {selected}
    has_result = False
    while pending:
        for child in children.get(pending.pop(), ()):
            sid = child.get("id")
            if not isinstance(sid, str) or sid in visited or unique(sid) is not child:
                continue
            visited.add(sid)
            pending.append(sid)
            if child.get("op") != "execute_tool":
                continue
            attrs = child.get("attrs")
            result = attrs.get(_LATS_TOOL_RESULT) if isinstance(attrs, dict) else None
            if result is not None and (not isinstance(result, str) or result.strip()):
                has_result = True
    if not has_result:
        return None, "selected branch has no attributable recorded tool result"

    observations = set()
    for event in branch.get("events") or ():
        if not isinstance(event, dict) or event.get("name") != _LATS_EVALUATION:
            continue
        attrs = event.get("attrs")
        if not isinstance(attrs, dict):
            return None, "selected branch evaluation is malformed"
        criterion, verdict = attrs.get(_LATS_CRITERION), attrs.get(_LATS_VERDICT)
        if (not isinstance(criterion, str) or not criterion.strip()
                or not isinstance(verdict, str) or verdict not in ("pass", "fail")):
            return None, "selected branch evaluation is malformed"
        observations.add((criterion, verdict))
    if len(observations) != 1:
        return None, "selected branch evaluation is missing, ambiguous or conflicting"
    _, verdict = observations.pop()
    return verdict, f"selected branch recorded {verdict} for its declared criterion"


# Ref X-024: internal design (docs/tests/X-024.md; issue #1609); background: [LATS-2024]
@experimental_rule("X-024", what="The explicitly selected branch is supported by recorded tool results and its own criterion verdict (opt-in); n/a when selection or evidence is missing, ambiguous or conflicting.")
def _x_024(c: Ctx, tid: str) -> R:
    failures, incomplete = [], []
    passed = 0
    for run in c.runs:
        verdict, detail = _lats_branch_result(run)
        if verdict == "fail":
            failures.append(f"{run.input_id}#{run.rep}: {detail}")
        elif verdict == "pass":
            passed += 1
        else:
            incomplete.append(detail)
    if failures:
        return ok(False, "; ".join(failures[:3]))
    need(not incomplete and passed, "; ".join(dict.fromkeys(incomplete)) or "no selected branch evidence")
    return ok(True, f"{passed} run(s) have a supported selected branch")
