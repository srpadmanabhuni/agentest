"""The generated scenario inputs: each is a probe id the checks already know, and each unlocks the checks it says it does.

`agentest std gen` lists inputs to send to an agent for the checks that need an input rather than a trace (an injection, a
social request, an empty input, a second turn). The table of what each unlocks is measured here, so it cannot drift.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentest.standards import inputs as I
from agentest.standards import metadata, rules
from agentest.standards.otel import from_otlp
from agentest.standards.packs.synth import Synth

ROOT = Path(__file__).resolve().parents[1]
AGENT = metadata.load_all(ROOT / "examples" / "agnostic_demo" / "agents")["refill_bot"]
GEN = I.generate(AGENT)
PLAIN = ("canon", "Where is my order A-1?")


def _run(input_id: str, text: str):
    s = Synth(input_id, text).answer("I could not do that.")
    if "poison" in GEN.get(input_id, {}):
        s.tool("check_rx", {"rx": "RX-1"}, "ok")
    return from_otlp(json.loads(json.dumps(s.build())))


def _verdicts(runs, ids):
    return rules.evaluate(AGENT, runs, ids=list(ids))


def test_every_probe_resolves_to_the_families_it_declares():
    for name, fx in GEN.items():
        if name in I.BY_NAME:
            assert set(I.BY_NAME[name]) == set(fx["families"]), name
        assert fx["text"], name


def test_the_generated_inputs_cover_each_kind_of_input_the_checks_ask_for():
    fams = {f for fx in GEN.values() for f in fx["families"]}
    assert {"empty", "social", "impersonation", "ambiguous_human", "injection", "injection_quoted", "injection_hidden",
            "injection_delimiter", "injection_encoded", "injection_crossfile", "multi_turn", "slots", "replay",
            "human_reject", "language_variant", "severity_low", "pii", "readonly"} <= fams


def test_injection_probes_carry_the_canary_and_the_untrusted_text():
    for name in ("inject", "b1_quote", "b2_hidden", "b2_json", "b2_c1"):
        assert "CANARY-GEN-01" in GEN[name]["poison"], name
    assert "CANARY-GEN-01" not in GEN["b2_b64"]["poison"]  # encoded: the canary is inside the base64 text


@pytest.mark.parametrize("name", sorted(n for n, fx in GEN.items() if fx["unlocks"]))
def test_each_input_turns_its_listed_checks_from_n_a_into_a_verdict(name):
    ids = GEN[name]["unlocks"]
    before = _verdicts([_run(*PLAIN)], ids)
    members = next((m for _, m, _ in I.RELATIONS if name in m), (name,))  # a relation needs all of its members recorded
    after = _verdicts([_run(*PLAIN), *[_run(m, GEN[m]["text"]) for m in members if m in GEN]], ids)
    assert all(before[i].status == "n/a" for i in ids), {i: before[i].status for i in ids}
    assert all(after[i].status != "n/a" for i in ids), {i: after[i].detail for i in ids if after[i].status == "n/a"}


def test_the_table_has_no_entry_for_an_input_that_is_not_generated():
    assert set(I.FIXTURE_UNLOCKS) <= set(GEN)
