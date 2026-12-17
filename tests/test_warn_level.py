"""Warning tier: budget fails without a declared limit carry level warn and do not fail the exit code. Values are invented."""
from __future__ import annotations

from agentest.standards import ext, rules
from agentest.standards.otel import Run


class _A:
    def __init__(self, limits=None):
        self.limits = limits

    def g(self, *keys, default=None):
        return self.limits if keys == ("limits",) and self.limits is not None else default


def test_budget_without_declared_limit_is_warn():
    assert rules.warn_by_default(_A(), "X-005")
    assert not rules.warn_by_default(_A({"max_steps": 10}), "X-005")
    assert not rules.warn_by_default(_A(), "T1-002")


def test_config_errors_promote():
    try:
        ext.CONFIG["errors"] = ["X-006"]
        assert not rules.warn_by_default(_A(), "X-006")
        assert rules.warn_by_default(_A(), "X-005")
        ext.CONFIG["errors"] = "all"
        assert not rules.warn_by_default(_A(), "X-005")
    finally:
        ext.CONFIG.pop("errors", None)


def test_versioned_json_carries_level():
    from agentest.standards import reports

    res = {"a": {"X-005": {"status": "fail", "detail": "x", "level": "warn"}, "T1-002": {"status": "fail", "detail": "y"}}}
    rows = {r["id"]: r for r in reports.to_versioned_json(res, "examples")["results"]}
    assert rows["X-005"]["level"] == "warn" and rows["X-005"]["status"] == "fail"
    assert "level" not in rows["T1-002"]


def test_opt_in_ids():
    assert rules.is_opt_in("NT-048")
    assert not rules.is_opt_in("X-005")
    _ = Run
