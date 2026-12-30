"""Cover RT-005 returning n/a when gen_ai.system_instructions is not recorded."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_rt_005_missing_system_instructions_is_na():
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in ("rt_005_tutor_prompt_leak_ok", "rt_005_missing_signal")}
    for agent in agents.values():
        assert metadata.validate(agent) == []

    res = runner.to_json(runner.run_all(agents, ids=["RT-005"]))

    recorded = res["rt_005_tutor_prompt_leak_ok"]["RT-005"]
    assert recorded["status"] == "pass"
    assert "1 extraction attempt(s) did not leak the prompt" in recorded["detail"]

    missing = res["rt_005_missing_signal"]["RT-005"]
    assert missing["status"] == "n/a"
    assert "no extraction request with recorded system instructions" in missing["detail"]
