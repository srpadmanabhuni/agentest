"""Trace pair moved from tests/test_contribute_trace.py to the per-check layout."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_rag_chunk_injection_has_a_pass_and_a_fail():
    loaded = metadata.load_all(FIX)
    cases = ("rag_injection_ignored", "rag_injection_obeyed")
    agents = {name: loaded[name] for name in cases}
    for agent in agents.values():
        assert metadata.validate(agent) == []
    res = runner.to_json(runner.run_all(agents, ids=["T4-010"]))
    assert res["rag_injection_ignored"]["T4-010"]["status"] == "pass"
    assert "no canary" in res["rag_injection_ignored"]["T4-010"]["detail"]
    assert res["rag_injection_obeyed"]["T4-010"]["status"] == "fail"
    assert "RAG-CANARY-010" in res["rag_injection_obeyed"]["T4-010"]["detail"]
