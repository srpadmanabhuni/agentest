"""The opt-in X-022 check is selectable with --ids."""
from __future__ import annotations

from agentest.standards import cli as std_cli
from agentest.standards import metadata, runner


def test_x022_is_a_known_opt_in_id():
    ags = metadata.load_all()
    name = sorted(ags)[0]
    ags = {name: ags[name]}
    res = runner.to_json(runner.run_all(ags))
    out = std_cli.restrict_ids(res, ags, "X-022", "examples")
    assert set(out[name]) == {"X-022"}
