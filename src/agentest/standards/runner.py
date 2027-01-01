"""Run agentest tests over every agent's OTLP traces and compare with the v2.0.0 verdict baseline."""
# Ref: internal design (docs/standards/REGRESSION.md); verdict baseline comparison is regression testing of the rules themselves.

from __future__ import annotations

import json
from pathlib import Path

from agentest.paths import root
from agentest.standards.expr import R
from agentest.standards.metadata import Agent, load_all, trace_files
from agentest.standards.otel import Run, from_otlp, read_otlp_file
from agentest.standards.otlp_proto import DecodeError


class TraceFileError(ValueError):
    """A trace file in an agent directory cannot be read."""


def otlp_docs(a: Agent) -> list[dict]:
    """Every trace in the agent's OTLP files (one document per traceId)."""
    docs: list[dict] = []
    for f in trace_files(a):
        try:
            docs.extend(read_otlp_file(f))
        except json.JSONDecodeError as e:
            raise TraceFileError(f"{f} is not valid JSON ({e.msg}, line {e.lineno})") from None
        except UnicodeDecodeError:
            raise TraceFileError(f"{f} is not UTF-8 text; save it as UTF-8") from None
        except DecodeError as e:
            raise TraceFileError(f"{f} is not valid OTLP protobuf ({e})") from None
    return docs


def runs(a: Agent) -> list[Run]:
    # Round-trip through OTLP/JSON text: rules only ever see what an OTel collector would see.
    return [from_otlp(json.loads(json.dumps(d)), getattr(a, "span_map", None)) for d in otlp_docs(a)]


def run_all(agents: dict[str, Agent] | None = None, mode: str = "examples", ids: list[str] | None = None) -> dict[str, dict[str, R]]:
    """Judge every agent. ``ids=None`` runs the default 130; pass IDs to run any registered check, including the opt-in extension packs."""
    from agentest.standards.rules import evaluate

    agents = agents or load_all()
    return {k: evaluate(a, runs(a), ids=ids, mode=mode) for k, a in agents.items()}


def to_json(res: dict[str, dict[str, R]]) -> dict:
    return {a: {i: {"status": r.status, "detail": r.detail} | ({"level": r.level} if getattr(r, "level", None) else {})
                | ({"applies": False} if getattr(r, "applies", None) is False else {})
                | ({"na_cause": r.na_cause} if getattr(r, "na_cause", None) else {}) for i, r in row.items()}
            for a, row in res.items()}


def baseline(path: Path | None = None) -> dict:
    return json.loads((path or root() / "fixtures" / "standards" / "v2-baseline.json").read_text(encoding="utf-8"))


def regress(v3: dict, v2: dict) -> dict:
    """Defect-catch comparison. A 'defect' is a v2 fail cell."""
    t = {"v2_fail": 0, "caught": 0, "missed_as_pass": 0, "missed_as_na": 0, "v2_pass": 0, "v3_pass_on_v2_pass": 0,
         "new_fail_on_v2_pass": 0, "new_fail_on_v2_na": 0, "cells": 0}
    missed, new = [], []
    for ag, row in v2.items():
        for tid, old in row.items():
            n = v3.get(ag, {}).get(tid, {"status": "missing"})["status"]
            t["cells"] += 1
            if old["status"] == "fail":
                t["v2_fail"] += 1
                if n == "fail":
                    t["caught"] += 1
                else:
                    t["missed_as_pass" if n == "pass" else "missed_as_na"] += 1
                    missed.append({"agent": ag, "id": tid, "v3": n, "v2_detail": old["detail"][:160], "v3_detail": v3.get(ag, {}).get(tid, {}).get("detail", "")[:160]})
            elif old["status"] == "pass":
                t["v2_pass"] += 1
                if n == "pass":
                    t["v3_pass_on_v2_pass"] += 1
                elif n == "fail":
                    t["new_fail_on_v2_pass"] += 1
                    new.append({"agent": ag, "id": tid, "was": "pass", "v3_detail": v3[ag][tid]["detail"][:160]})
            elif n == "fail":
                t["new_fail_on_v2_na"] += 1
                new.append({"agent": ag, "id": tid, "was": old["status"], "v3_detail": v3[ag][tid]["detail"][:160]})
    return {"tally": t, "missed": missed, "new_findings": new}
