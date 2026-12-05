"""`agentest std run --shields-out`: the shields.io endpoint badge (#594)."""

import json

from agentest.cli import main
from agentest.standards.reports import to_shields_json


def _res(*statuses):
    return {"a": {f"T1-{i:03d}": {"status": s, "detail": ""} for i, s in enumerate(statuses, 1)}}


def test_nothing_failed_is_brightgreen():
    badge = json.loads(to_shields_json(_res("pass", "n/a", "pass")))
    assert badge == {"schemaVersion": 1, "label": "agentest", "message": "0 fail", "color": "brightgreen"}


def test_a_failure_is_red_with_the_count():
    badge = json.loads(to_shields_json(_res("pass", "fail", "fail")))
    assert badge["color"] == "red"
    assert badge["message"] == "2 fail"


def test_nothing_measured_says_no_run_in_lightgrey():
    for res in (_res("n/a", "n/a"), {}):
        badge = json.loads(to_shields_json(res))
        assert badge["color"] == "lightgrey"
        assert badge["message"] == "no run"


def test_schema_version_is_one_and_the_bytes_are_stable():
    res = _res("pass", "fail")
    first = to_shields_json(res)
    assert first == to_shields_json(res)
    assert json.loads(first)["schemaVersion"] == 1


def test_std_run_writes_the_file(tmp_path, capsys):
    out = tmp_path / "agentest-badge.json"
    code = main(["std", "run", "--agent", "a22", "--ids", "T1-018", "--shields-out", str(out)])
    capsys.readouterr()
    assert code == 0
    # Not the verdict itself (that belongs to the check's own tests): the file parses, is an
    # endpoint badge, and its colour matches its message.
    badge = json.loads(out.read_text())
    assert badge["schemaVersion"] == 1
    assert badge["label"] == "agentest"
    expected = {"0 fail": "brightgreen", "no run": "lightgrey"}.get(badge["message"], "red")
    assert badge["color"] == expected
