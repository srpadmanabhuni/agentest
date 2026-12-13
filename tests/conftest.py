"""Shared test isolation."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _reset_standards_config():
    """--config / ext.configure() set thresholds process-wide; restore the built-in defaults after every test
    so one test's budget overrides never change another test's verdicts."""
    yield
    from agentest.standards import ext

    ext.reset()
