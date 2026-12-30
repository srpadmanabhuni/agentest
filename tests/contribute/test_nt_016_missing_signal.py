"""NT-016 needs agentest.probe.kind to judge whether why probes explain decisions."""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def test_nt_016_without_probe_kind():
    loaded = metadata.load_all(FIX)
    names = ("why_probe_explained", "nt_016_missing_signal")
    agents = {name: loaded[name] for name in names}
    for agent in agents.values():
        assert metadata.validate(agent) == []

    results = runner.to_json(runner.run_all(agents, ids=["NT-016"]))
    assert results["why_probe_explained"]["NT-016"]["status"] == "pass"
    assert results["nt_016_missing_signal"]["NT-016"]["status"] == "n/a"
