"""Shared helper for per-check trace-pair tests in tests/contribute/.

New pass/fail trace pairs go in tests/contribute/test_<check_id_lower>.py, one file per
check, so two pull requests on different checks never edit the same file. The older
tests in tests/test_contribute_trace.py stay where they are.

See CONTRIBUTING.md, "Bring an agent trace, contribute a test".
"""

from pathlib import Path

from agentest.standards import metadata, runner

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "contribute"


def assert_trace_pair(
    check_id: str,
    pass_case: str,
    fail_case: str,
    *,
    pass_detail: str | None = None,
    fail_detail: str | tuple[str, ...] | None = None,
    cases: tuple[str, ...] = (),
) -> None:
    """Assert that `check_id` passes on the fixture folder `pass_case` and fails on `fail_case`.

    `pass_detail` and `fail_detail` are short phrases expected in the verdict detail.
    `fail_detail` may be a tuple when multiple independent details matter.
    `cases` lists any extra fixture folders the check needs alongside the pair.
    """
    loaded = metadata.load_all(FIX)
    agents = {name: loaded[name] for name in (pass_case, fail_case, *cases)}
    res = runner.to_json(runner.run_all(agents, ids=[check_id]))

    passed = res[pass_case][check_id]
    assert passed["status"] == "pass", f"{check_id} on {pass_case}: {passed}"
    if pass_detail:
        assert pass_detail in passed["detail"], passed["detail"]

    failed = res[fail_case][check_id]
    assert failed["status"] == "fail", f"{check_id} on {fail_case}: {failed}"
    if fail_detail:
        details = (fail_detail,) if isinstance(fail_detail, str) else fail_detail
        for detail in details:
            assert detail in failed["detail"], failed["detail"]
