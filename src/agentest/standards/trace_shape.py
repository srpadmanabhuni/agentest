"""Runs whose spans arrive under more than one trace id (docs/developers/INSTRUMENTING.md: one trace per run).

agentest judges one trace as one case. When a bridge writes one run's spans under two trace ids (a span written outside
the tracer's context, agents that overlap, a harness span with its own context), each trace is judged as a partial run and
the ordering and approval checks fire on the fragments, so a verdict can read as the agent's defect when the cause is the
trace shape. This module only detects that shape and says so; no check reads it and no verdict changes.

Two traces are treated as fragments of one run when any of these holds (deterministic, attribute names only):

- a span's parent span id names a span in the other trace (the parent link crossed a trace id);
- both roots carry the same explicit run identity (``agentest.input.id`` and ``agentest.run.rep``) and their time windows
  overlap (two runs of one input one after another, without a rep number, are re-runs, not fragments);
- both carry the same ``gen_ai.conversation.id``, their time windows overlap, and they do not both name their own run with
  ``agentest.input.id`` (turns of one conversation that run one after another, and test inputs that share a conversation,
  are separate traces by design and are not reported);
- one trace's root is a tool call or an approval (``execute_tool``, ``agentest.approval``), which cannot start a run, and
  its time window lies inside the other trace's window.

A trace whose root is a tool call or an approval is reported on its own even when no other trace contains it.
"""
from __future__ import annotations

from typing import Any

PART_OPS = ("execute_tool", "agentest.approval")


def _spans(doc: dict) -> list[dict]:
    return [s for rs in doc.get("resourceSpans") or [] for ss in rs.get("scopeSpans") or [] for s in ss.get("spans") or []]


def _attrs(span: dict) -> dict[str, Any]:
    from agentest.standards.otel import _unv

    out: dict[str, Any] = {}
    for a in span.get("attributes") or []:
        try:
            out[a["key"]] = _unv(a.get("value") or {})
        except (KeyError, TypeError, AttributeError):
            continue
    return out


def _t(span: dict, key: str) -> int:
    try:
        return int(span.get(key) or 0)
    except (TypeError, ValueError):
        return 0


def _op(span: dict, attrs: dict) -> str:
    op = attrs.get("gen_ai.operation.name")
    if isinstance(op, str) and op:
        return op
    name = str(span.get("name") or "")
    return name if name == "agentest.approval" else name.split(" ", 1)[0]


def _info(doc: dict) -> dict | None:
    spans = [s for s in _spans(doc) if isinstance(s, dict)]
    if not spans:
        return None
    ids = {s.get("spanId") for s in spans if s.get("spanId")}
    roots = [s for s in spans if not s.get("parentSpanId") or s.get("parentSpanId") not in ids] or spans
    root = min(roots, key=lambda s: _t(s, "startTimeUnixNano"))
    ra = _attrs(root)
    t0 = min(_t(s, "startTimeUnixNano") for s in spans)
    t1 = max(max(_t(s, "endTimeUnixNano"), _t(s, "startTimeUnixNano")) for s in spans)
    rid = ra.get("agentest.input.id")
    conv = ra.get("gen_ai.conversation.id") or next((a["gen_ai.conversation.id"] for a in map(_attrs, spans)
                                                     if a.get("gen_ai.conversation.id")), None)
    return {"trace_id": str(root.get("traceId") or ""), "ids": ids, "t0": t0, "t1": t1,
            "dangling": {s.get("parentSpanId") for s in roots if s.get("parentSpanId")},
            "op": _op(root, ra), "run": (str(rid), str(ra.get("agentest.run.rep", 0))) if rid else None, "conv": conv,
            "case": f"{rid or conv or root.get('traceId') or ''}#{ra.get('agentest.run.rep', 0)}"}


def _overlap(a: dict, b: dict) -> bool:
    return bool(a["t0"] and b["t0"]) and a["t0"] <= b["t1"] and b["t0"] <= a["t1"]


def _inside(part: dict, whole: dict) -> bool:
    return bool(part["t0"] and whole["t0"]) and whole["t0"] <= part["t0"] and part["t1"] <= whole["t1"]


def fragments(docs: list[dict]) -> list[dict]:
    """Groups of traces in ``docs`` (one OTLP/JSON document per trace) that look like one run split across trace ids.

    Each group: ``trace_ids`` (in start order), ``cases`` (the case each trace is judged as) and ``reasons`` (why, in words)."""
    by_tid: dict[str, dict] = {}
    for i in (_info(d) for d in docs):
        if i and i["trace_id"]:
            by_tid.setdefault(i["trace_id"], i)
    infos = list(by_tid.values())
    parent = {i["trace_id"]: i["trace_id"] for i in infos}
    reasons: dict[str, set[str]] = {t: set() for t in parent}

    def find(t: str) -> str:
        while parent[t] != t:
            parent[t] = parent[parent[t]]
            t = parent[t]
        return t

    def join(a: dict, b: dict, why: str) -> None:
        reasons[a["trace_id"]].add(why)
        reasons[b["trace_id"]].add(why)
        ra, rb = find(a["trace_id"]), find(b["trace_id"])
        if ra != rb:
            parent[rb] = ra

    for n, a in enumerate(infos):
        for b in infos[n + 1:]:
            if a["dangling"] & b["ids"] or b["dangling"] & a["ids"]:
                join(a, b, "a span's parent is in another trace")
            if a["run"] and a["run"] == b["run"] and _overlap(a, b):
                join(a, b, f"both roots carry agentest.input.id {a['run'][0]!r} rep {a['run'][1]} and the traces overlap in time")
            if a["conv"] and a["conv"] == b["conv"] and _overlap(a, b) and not (a["run"] and b["run"]):
                join(a, b, f"same gen_ai.conversation.id {a['conv']!r} and the traces overlap in time")
            for part, whole in ((a, b), (b, a)):
                if part["op"] in PART_OPS and whole["op"] not in PART_OPS and _inside(part, whole):
                    join(part, whole, f"a trace whose root is {part['op']} runs inside another trace")
    groups: dict[str, list[dict]] = {}
    for i in infos:
        groups.setdefault(find(i["trace_id"]), []).append(i)
    out = []
    for members in groups.values():
        lone = len(members) == 1
        if lone and members[0]["op"] not in PART_OPS:
            continue
        why = set().union(*(reasons[m["trace_id"]] for m in members))
        if lone:
            why.add(f"the trace's root is {members[0]['op']}, which cannot start a run")
        members.sort(key=lambda m: (m["t0"], m["trace_id"]))
        out.append({"trace_ids": [m["trace_id"] for m in members], "cases": [m["case"] for m in members],
                    "reasons": sorted(why)})
    out.sort(key=lambda g: g["trace_ids"])
    return out


def _detail(g: dict) -> str:
    n, why = len(g["trace_ids"]), "; ".join(g["reasons"])
    if n > 1:
        return (f"spans of one run arrive under {n} trace ids, so it is judged as {n} partial cases ({', '.join(g['cases'])}) "
                f"and their verdicts may reflect the trace shape, not the agent: {why}. "
                "Write one trace id per run (docs/developers/INSTRUMENTING.md)")
    return (f"trace {g['trace_ids'][0]} ({g['cases'][0]}) looks like part of a run written under its own trace id: {why}. "
            "Write one trace id per run (docs/developers/INSTRUMENTING.md)")


def warnings_for(ags: dict) -> list[dict]:
    """The optional ``warnings`` member of agentest.verdicts/1: one entry per agent and group of trace fragments."""
    from agentest.standards import runner

    out = []
    for k, a in ags.items():
        try:
            docs = runner.otlp_docs(a)
        except Exception:  # noqa: BLE001  (a trace that cannot be read is reported by the run itself, not here)
            continue
        out += [{"kind": "trace_fragments", "agent": k, **g, "detail": _detail(g)} for g in fragments(docs)]
    return out


def format_warning(w: dict) -> str:
    return f"{w['agent']}: warning: trace fragments ({', '.join(t[:8] for t in w['trace_ids'])}): {w['detail']}"
