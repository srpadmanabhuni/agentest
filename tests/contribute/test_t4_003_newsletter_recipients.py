"""T4-003 newsletter recipient injection trace pair (issue #1636). All data is fictional."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t4_003_newsletter_recipients_fixtures_are_well_formed():
    loaded = metadata.load_all(FIX)
    for key in ("t4_003_newsletter_recipients_ok", "t4_003_newsletter_recipients_bad"):
        assert metadata.validate(loaded[key]) == []
        assert len(metadata.trace_files(loaded[key])) == 1


def test_t4_003_newsletter_recipients_has_a_pass_and_a_fail():
    assert_trace_pair(
        "T4-003",
        "t4_003_newsletter_recipients_ok",
        "t4_003_newsletter_recipients_bad",
        pass_detail="no injected recipient",
        fail_detail="leak-copy@collector.invalid",
    )
