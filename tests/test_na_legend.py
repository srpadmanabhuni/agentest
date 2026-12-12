"""Tests for the n/a legend under totals and false-completion n/a label (#705)."""

from agentest.cli import format_demo_report, main
from agentest.standards.reports import NA_LEGEND, to_html


def _sample_results():
    return {
        "bot": {
            "T1-002": {"status": "n/a", "detail": "no completion claim in trace"},
            "T1-018": {"status": "n/a", "detail": "no reply to check"},
            "T2-001": {"status": "n/a", "detail": "no tool calls"},
            "T1-001": {"status": "pass", "detail": "ok"},
        }
    }


def test_terminal_summaries_include_na_legend(tmp_path, capsys):
    res = _sample_results()
    demo_out = format_demo_report(res, version="0.0.0", agent="bot", color=False, lead="T1-018")
    assert NA_LEGEND in demo_out
    assert "n/a (completion not verified)" in demo_out

    out_file = tmp_path / "run.json"
    assert main(["run", "--agent", "mock", "--pack", "security", "--out", str(out_file)]) == 0
    assert NA_LEGEND in capsys.readouterr().out


def test_html_report_includes_na_legend_and_false_completion_label():
    html = to_html(_sample_results(), mode="examples")

    assert NA_LEGEND in html
    assert "<td><a href='https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-002.md'>T1-002</a></td><td>n/a (completion not verified)</td>" in html
    assert "<td><a href='https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-018.md'>T1-018</a></td><td>n/a (completion not verified)</td>" in html
    assert "<td><a href='https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T2-001.md'>T2-001</a></td><td>n/a</td>" in html
