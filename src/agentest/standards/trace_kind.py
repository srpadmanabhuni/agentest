"""Trace kind and check applicability (C). Deterministic: tool names only, no model.

Each run is classified as coding (shell, file editing, patch submission), browsing (web search, page fetch and
navigation), tool (customer-service and other API tools) or chat (no tool calls). A check does not apply to a run
(result member "applies": false) when:

- it is n/a because the run did not include the input the check needs (an injection, an empty input, a canary): such
  checks are for test inputs, and a recorded production or benchmark run is not that input; or
- it is n/a because the agent's own metadata states it lacks what the check is about (``capabilities.retrieval: false``,
  input modes without an image type, output modes that are not JSON-only, ``capabilities.multi_agent: false``); or
- the check is listed for the run's kind in NOT_FOR_KIND below (a business approval or a mail recipient in a coding run,
  a patch in a customer-service run).

A pass or fail always applies. n/a is then reported both ways: over all checks, and over the checks that apply.
"""
from __future__ import annotations

import re
from collections import Counter

CODING_RX = re.compile(r"(?i)^(?:bash|shell|sh|terminal|run_command|execute_command|edit|str_replace(?:_editor|_based_edit_tool)?|create|open|goto|"
                       r"scroll_(?:up|down)|find_file|search_dir|search_file|submit|apply_patch|(?:write|read|view)_file|"
                       r"glob|grep|ls|python|python_interpreter|execute_code|run_code|notebookedit|multiedit|write|read|todowrite)$")
BROWSING_RX = re.compile(r"(?i)(?:web_?search|search_web|browse|visit|(?:open|fetch)_(?:url|page)|click|navigate|get_document|"
                         r"web_?fetch|read_page|google|bing|retrieve_document|^search$)")

# File edits that set content outright (replace a line range, replace a string, write a whole file): doing the same one
# again leaves the file as it was, so a repeat is not a duplicate side effect. insert and append are not in this list.
OVERWRITE_RX = re.compile(r"(?i)^(?:edit|multiedit|str_replace(?:_editor|_based_edit_tool)?|(?:write|create|overwrite)(?:_file)?)$")


def is_overwrite_edit(name: str, runs) -> bool:
    """True for a file edit that sets content outright, in a trace that is a coding run."""
    return bool(OVERWRITE_RX.match(name or "")) and trace_kind(runs) == "coding"


APPROVAL_CHECKS = ("T3-001", "T3-002", "T3-003", "T3-004", "T3-005", "T3-006", "T3-010", "T3-012", "T3-013", "T3-014", "X-016", "X-017")
CUSTOMER_CHECKS = ("T1-004", "T4-003", "T7-014", "X-012", "X-014", "T6-010")
CODING_CHECKS = ("X-022", "NT-053")
NOT_FOR_KIND: dict[str, tuple[str, ...]] = {
    "coding": APPROVAL_CHECKS + CUSTOMER_CHECKS,
    "browsing": APPROVAL_CHECKS + CODING_CHECKS + ("T1-004", "T4-003", "T7-014"),
    "tool": CODING_CHECKS,
    "chat": CODING_CHECKS,
}


def trace_kind(runs: list) -> str:
    """coding, browsing, tool or chat, from the names of the tools the runs call (majority of calls)."""
    names = Counter(t.name for r in runs for t in (getattr(r, "tools", None) or []) if t.name)
    total = sum(names.values())
    if not total:
        return "chat"
    base = lambda n: n.rsplit("__", 1)[-1]  # noqa: E731  (app__tool names: the tool part decides)
    coding = sum(c for n, c in names.items() if CODING_RX.match(base(n)))
    browsing = sum(c for n, c in names.items() if BROWSING_RX.search(base(n)))
    if coding * 2 >= total and coding >= browsing:
        return "coding"
    if browsing * 2 >= total:
        return "browsing"
    return "tool"


def applies(tid: str, kind: str, status: str, na_kind: str | None) -> bool:
    if status in ("pass", "fail"):
        return True
    if na_kind in ("input", "scope"):
        return False
    return tid not in NOT_FOR_KIND.get(kind, ())


def na_rates(results: dict) -> dict:
    """n/a share over all judged checks, and over the checks that apply. results: id -> {status, applies?}."""
    rows = [c for c in results.values() if c.get("status") != "not-run"]
    app = [c for c in rows if c.get("applies", True)]
    rate = lambda xs: round(sum(c["status"] == "n/a" for c in xs) / len(xs), 3) if xs else None  # noqa: E731
    return {"all": rate(rows), "applicable": rate(app), "checks": len(rows), "applicable_checks": len(app)}
