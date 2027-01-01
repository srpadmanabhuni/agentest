"""Regression tests for epoch timestamp conversion in trace_import._ns."""

from __future__ import annotations

import pytest

from agentest.standards.trace_import import _ns


def test_ns_converts_epoch_microseconds_to_nanoseconds():
    # 2026-12-31T00:00:00Z in microseconds (~1.798e15)
    us = 1_798_675_200_123_456
    assert _ns(us) == us * 1_000


def test_ns_preserves_exact_integer_nanoseconds_without_float_precision_loss():
    ns = 1_798_675_200_123_456_789
    assert _ns(ns) == ns


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_ns_returns_none_for_non_finite_floats(bad):
    assert _ns(bad) is None


def test_ns_preserves_seconds_milliseconds_and_iso8601():
    assert _ns(1_700_000_000) == 1_700_000_000_000_000_000
    assert _ns(1_700_000_000_123) == 1_700_000_000_123_000_000
    assert _ns("2026-01-01T00:00:00Z") == 1_767_225_600_000_000_000
