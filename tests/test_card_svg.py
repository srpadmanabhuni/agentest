"""Self-contained result cards from standard runs (#595)."""

import json
import xml.etree.ElementTree as ET

import pytest

from agentest.cli import main
from agentest.standards.reports import to_card_svg


def _cell(status, detail=""):
    return {"status": status, "detail": detail}


def test_passing_card_is_accessible_and_self_contained():
    root = ET.fromstring(to_card_svg({"demo": {"T1-001": _cell("pass"), "T2-001": _cell("n/a")}}))
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    assert root.get("viewBox") == "0 0 1200 630"
    assert root.get("role") == "img"
    assert root[0].text == root.get("aria-label")
    assert "1 pass, 0 fail, 1 n/a" in root.get("aria-label")
    text = "".join(root.itertext())
    assert "agentest result" in text and "demo" in text and "pip install agentest-ai" in text
    assert "All measured checks passed" in text
    assert not any(e.tag.endswith(("image", "script", "foreignObject")) for e in root.iter())


@pytest.mark.parametrize("res", [{}, {"demo": {"x": _cell("n/a")}}])
def test_nothing_measured_is_not_a_pass(res):
    svg = to_card_svg(res)
    assert "No checks measured" in svg
    assert "All measured checks passed" not in svg


def test_not_run_is_separate_from_na():
    svg = to_card_svg({"demo": {"x": _cell("not-run")}})
    assert "No checks measured" in svg and "0 n/a, 1 not run" in svg


def test_long_agent_name_leaves_room_for_the_failure_detail():
    svg = to_card_svg({"a" * 120: {"X-001": _cell("fail", "missing value")}, "b": {}})
    assert "… / missing value" in svg


def test_three_failures_in_stable_order_across_agents():
    rows = {"X-003": _cell("fail", "third"), "X-001": _cell("fail", "second"), "X-004": _cell("fail", "fourth")}
    res = {"bravo": rows, "alpha": {"T1-001": _cell("fail", "first")}}
    svg = to_card_svg(res)
    assert svg == to_card_svg({"alpha": res["alpha"], "bravo": dict(reversed(rows.items()))})
    assert "2 agents" in svg and "0 pass, 4 fail, 0 n/a" in svg and "3 of 4 shown" in svg
    assert svg.index("alpha / first") < svg.index("bravo / second") < svg.index("bravo / third")
    assert "X-004" not in svg and "fourth" not in svg


def test_trace_text_is_escaped_single_line_and_truncated():
    detail = '<script>\x00\n& "quote"\t' + "数据" * 100 + "end-of-line"
    svg = to_card_svg({'a<&"': {"X<1": _cell("fail", detail)}})
    root = ET.fromstring(svg)
    assert "<script>" not in svg and "&lt;script&gt;" in svg
    assert 'a<&"' in root.get("aria-label")
    assert "X<1" in "".join(root.itertext())
    line = next(t for t in root.itertext() if "<script>" in t)
    assert '\ufffd & "quote" 数据' in line and line.endswith("…")
    assert "end-of-line" not in svg and len(line.splitlines()) == 1


def test_std_run_writes_the_card_without_changing_verdicts_or_exit_code(tmp_path, capsys):
    out = tmp_path / "card.svg"
    args = ["std", "run", "--agent", "a22", "--strict", "--format", "json"]
    assert main(args) == 1
    baseline = json.loads(capsys.readouterr().out)
    assert main([*args, "--card-out", str(out)]) == 1
    assert json.loads(capsys.readouterr().out) == baseline
    assert "T1-018" in "".join(ET.parse(out).getroot().itertext())


def test_card_respects_ids_and_can_accompany_a_badge(tmp_path, capsys):
    out, badge = tmp_path / "card.svg", tmp_path / "badge.svg"
    args = ["std", "run", "--agent", "a22", "--ids", "T1-018", "--card-out", str(out), "--badge-out", str(badge)]
    assert main(args) == 0
    capsys.readouterr()
    assert "0 pass, 1 fail, 0 n/a" in ET.parse(out).getroot().get("aria-label")
    assert ET.parse(badge).getroot().get("aria-label") == "agentest: 1 fail"
