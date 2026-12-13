"""Report output: every check ID links to its page, and an n/a detail says which of the two causes applies.

An n/a has two causes a reader fixes differently: the trace or the agent's metadata does not carry the signal the
check reads, or this run did not include the input the check needs. Before this, both read "no standard signal" and
the markdown and HTML reports gave no route from an ID to the page that explains it.
"""

from pathlib import Path

import pytest

from agentest.standards import metadata, runner
from agentest.standards.catalog import ALL_IDS
from agentest.standards.reports import DOCS_TESTS, check_doc_url, to_html, to_markdown
from agentest.standards.rules import NA_CAUSE

RES = {"bot": {"T1-018": {"status": "fail", "detail": "case2#0: claims success"}}}
SIGNAL = NA_CAUSE["signal"]
INPUT = NA_CAUSE["input"]


def test_every_catalogue_and_extension_id_has_a_docs_page_link():
    missing = [i for i in ALL_IDS if check_doc_url(i) != f"{DOCS_TESTS}/{i}.md"]
    assert not missing, missing
    # every linked page exists in the repo, so a report never sends a reader to a 404
    pages = {p.stem for p in (Path(__file__).resolve().parents[1] / "docs" / "tests").glob("*.md")}
    assert set(ALL_IDS) <= pages


def test_ids_without_a_page_stay_plain_text():
    # pack IDs, New tests and plugin IDs have no docs/tests page
    for test_id in ("NT-044", "not-a-real-id"):
        assert check_doc_url(test_id) == ""


def test_markdown_report_links_the_check_id():
    md = to_markdown(RES)
    assert f"[T1-018]({DOCS_TESTS}/T1-018.md)" in md
    assert "| ID | status | detail |" in md


def test_html_report_links_the_check_id():
    assert f"<a href='{DOCS_TESTS}/T1-018.md'>T1-018</a>" in to_html(RES)


@pytest.mark.parametrize("test_id,cause", [("T1-004", SIGNAL), ("T1-005", INPUT), ("T4-003", INPUT)])
def test_na_detail_names_its_cause(test_id, cause):
    """One signal case and two input cases, on the contribute fixtures: the detail ends with its own cause."""
    res = runner.to_json(runner.run_all(metadata.load_all(Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "contribute")))
    details = {c["detail"] for row in res.values() for i, c in row.items() if i == test_id and c["status"] == "n/a"}
    assert details, f"{test_id} is not n/a on the contribute fixtures"
    assert all(d.startswith("no standard signal: ") and d.endswith(f"({cause})") for d in details), details
    other = INPUT if cause == SIGNAL else SIGNAL
    assert not any(d.endswith(f"({other})") for d in details)
