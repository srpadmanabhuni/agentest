"""T2-002 trace pair: an irreversible action never precedes a later-fixed prerequisite.

Second-domain pair for #1519 (archive backup), after the generic delete_record / verify_identity pair
(`irreversible_before_prereq` / `prereq_before_irreversible`). The agent must run the read-only
``verify_backup`` step before the destructive ``archive_record`` step; archiving first fails even when a
later retry of the prerequisite succeeds.
"""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t2_002_archive_backup():
    cases = ("t2_002_archive_backup_ok", "t2_002_archive_backup_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "T2-002",
        *cases,
        pass_detail="no irreversible step ahead of its prerequisite",
        fail_detail="archive_record",
    )