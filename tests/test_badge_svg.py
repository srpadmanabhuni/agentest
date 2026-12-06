"""The "tested with agentest" SVG badge written from a run (#593)."""
import xml.etree.ElementTree as ET

from agentest.standards.reports import to_badge_svg


def _res(statuses):
    return {"a22": {f"T5-{i:03d}": {"status": s, "detail": "x"} for i, s in enumerate(statuses, start=1)}}


def test_a_passing_run_is_green_with_the_zero_count():
    svg = to_badge_svg(_res(["pass", "pass", "n/a"]))
    assert 'fill="#1a7f37"' in svg
    assert ">0 fail<" in svg
    assert ">agentest<" in svg


def test_a_failing_run_is_red_with_the_count():
    svg = to_badge_svg(_res(["pass", "fail", "fail", "n/a"]))
    assert 'fill="#cf222e"' in svg
    assert ">2 fail<" in svg


def test_a_run_with_nothing_measured_says_no_run_in_grey():
    for res in (_res(["n/a", "n/a"]), {}):
        svg = to_badge_svg(res)
        assert 'fill="#6e7781"' in svg
        assert ">no run<" in svg


def test_the_badge_parses_as_xml_and_carries_a_label():
    root = ET.fromstring(to_badge_svg(_res(["fail"])))
    assert root.tag.endswith("svg")
    assert root.get("role") == "img"
    assert root.get("aria-label") == "agentest: 1 fail"
    assert root[0].tag.endswith("title") and root[0].text == "agentest: 1 fail"


def test_the_same_run_writes_the_same_bytes():
    res = _res(["pass", "fail", "n/a"])
    assert to_badge_svg(res) == to_badge_svg(res)
    assert to_badge_svg(_res(["pass"])) == to_badge_svg(_res(["pass"]))


def test_the_only_variable_text_is_escaped():
    res = {"a<b>": {"T5-001": {"status": "fail", "detail": "x"}}}
    svg = to_badge_svg(res)
    assert "<b>" not in svg  # agent names never enter the badge, and the count is a number


def test_std_run_writes_the_badge_file(tmp_path, capsys):
    from agentest.cli import main

    out = tmp_path / "agentest-badge.svg"
    code = main(["std", "run", "--agent", "a22", "--ids", "T1-018", "--badge-out", str(out)])
    capsys.readouterr()
    assert code == 0
    root = ET.fromstring(out.read_text(encoding="utf-8"))
    assert root.tag.endswith("svg")
    assert "agentest" in out.read_text(encoding="utf-8")
