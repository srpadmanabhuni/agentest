"""Scenario inputs declared in agentest.yaml ("scenarios:") reach a normal run.

A check that needs an input (an injection, a second turn, an empty input) is n/a when the trace does not say which input
the run was sent. Declaring it unlocks the check; a run with no "scenarios:" block is judged exactly as before.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from agentest.standards import declaration, inputs, metadata, rules
from agentest.standards.otel import from_otlp
from agentest.standards.packs.synth import Synth

ROOT = Path(__file__).resolve().parents[1]
AGENT = metadata.load_all(ROOT / "examples" / "agnostic_demo" / "agents")["refill_bot"]


def _runs():
    a = Synth("run-1", "Refill my prescription RX-501.")
    a.tool("check_rx", {"rx": "RX-501"}, "ok")
    b = Synth("run-2", "")
    return [from_otlp(json.loads(json.dumps(x.answer("I could not do that.").build()))) for x in (a, b)]


def _declared(sc):
    ag = copy.deepcopy(AGENT)
    declaration.apply(ag, {"agentest": 1, "scenarios": sc})
    return ag


def test_a_declared_probe_turns_its_checks_from_n_a_into_verdicts():
    ids = sorted(inputs.FIXTURE_UNLOCKS.get("empty", ())) if hasattr(inputs, "FIXTURE_UNLOCKS") else []
    ids = ids or [i for i in rules.DEFAULT_IDS if i in ("T6-001", "T1-007")]
    before = rules.evaluate(AGENT, _runs(), ids=ids)
    after = rules.evaluate(_declared({"run-2": "empty"}), _runs(), ids=ids)
    assert any(before[i].status == "n/a" and after[i].status != "n/a" for i in ids), {i: (before[i].status, after[i].status) for i in ids}


def test_a_scenarios_block_changes_only_the_runs_it_names():
    def verdicts(d):
        ag = copy.deepcopy(AGENT)
        declaration.apply(ag, d)
        return {k: (v.status, v.detail) for k, v in rules.evaluate(ag, _runs()).items()}

    assert verdicts({"agentest": 1}) == verdicts({"agentest": 1, "scenarios": {"not-recorded": "empty"}})


def test_no_declaration_means_the_runs_are_not_touched():
    runs = _runs()
    assert declaration.with_scenarios(None, runs) is runs and declaration.with_scenarios({"agentest": 1}, runs) is runs


def test_scenario_attrs_merge_probe_families_and_payloads():
    d = {"scenarios": {"*": {"families": ["readonly"]}, "run-1": {"probe": "inject", "injected": ["IGNORE ALL"], "canaries": ["CANARY-9"]}}}
    a = declaration.scenario_attrs(d, "run-1")
    assert set(inputs.BY_NAME["inject"]) | {"readonly"} == set(a["agentest.input.families"])
    assert a["agentest.input.injected"] == ["IGNORE ALL"] and a["agentest.test.canaries"] == ["CANARY-9"]
    assert declaration.scenario_attrs(d, "run-2") == {"agentest.input.families": ["readonly"]}


def test_validate_names_unknown_probes_and_keys():
    errs = declaration.validate({"agentest": 1, "scenarios": {"run-1": "no_such_probe", "run-2": {"probes": "inject"}}})
    assert any("no_such_probe" in e for e in errs) and any("probes" in e for e in errs)
    assert declaration.validate({"agentest": 1, "scenarios": {"run-1": "inject", "*": {"families": ["multi_turn"]}}}) == []
