"""CLI output does not print a total test or check count."""
from __future__ import annotations

import re

import pytest

from agentest.cli import main

COUNT = re.compile(r"x \d+ IDs|\b\d+ (?:opt-in |New )?test\(s\)")


def test_std_run_summary_has_no_id_total(capsys):
    assert main(["std", "run", "--agent", "a01"]) == 0
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert last.endswith("over 1 agent(s) (examples)")
    assert not COUNT.search(last)


@pytest.mark.parametrize("args", [["list"], ["list", "--packs"], ["list", "--profiles"], ["list", "--opt-in"], ["list", "--new-tests"]])
def test_list_prints_no_count(capsys, args):
    assert main(args) == 0
    assert not COUNT.search(capsys.readouterr().out)
