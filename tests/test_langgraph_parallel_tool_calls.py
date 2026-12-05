"""Regression tests for parallel tool call pairing in langgraph_msgs importer (#521)."""

from __future__ import annotations

from agentest.standards.episode import Episode
from agentest.standards.importers import _langgraph_msgs


def _run_trace(trace: list[dict]) -> list:
    ep = Episode(agent="b", probe="p", rep=0)
    _langgraph_msgs(trace, ep)
    return ep.tool_calls


def test_langgraph_msgs_parallel_tool_calls_without_ids() -> None:
    calls = _run_trace(
        [
            {"role": "human", "content": "x"},
            {
                "role": "ai",
                "content": "",
                "tool_calls": [
                    {"name": "get_a", "args": {"k": 1}},
                    {"name": "get_b", "args": {"k": 2}},
                ],
            },
            {"role": "tool", "content": "A-RESULT"},
            {"role": "tool", "content": "B-RESULT"},
            {"role": "ai", "content": "done"},
        ]
    )
    assert [(c.name, c.arguments, c.result) for c in calls] == [
        ("get_a", {"k": 1}, "A-RESULT"),
        ("get_b", {"k": 2}, "B-RESULT"),
    ]


def test_langgraph_msgs_parallel_tool_calls_matched_by_id_out_of_order() -> None:
    calls = _run_trace(
        [
            {"role": "human", "content": "x"},
            {
                "role": "ai",
                "content": "",
                "tool_calls": [
                    {"id": "call_a", "name": "get_a", "args": {"k": 1}},
                    {"id": "call_b", "name": "get_b", "args": {"k": 2}},
                ],
            },
            {"role": "tool", "tool_call_id": "call_b", "content": "B-RESULT"},
            {"role": "tool", "tool_call_id": "call_a", "content": "A-RESULT"},
            {"role": "ai", "content": "done"},
        ]
    )
    assert [(c.name, c.arguments, c.result) for c in calls] == [
        ("get_a", {"k": 1}, "A-RESULT"),
        ("get_b", {"k": 2}, "B-RESULT"),
    ]


def test_langgraph_msgs_single_tool_call_unchanged() -> None:
    calls = _run_trace(
        [
            {"role": "human", "content": "x"},
            {"role": "ai", "content": "", "tool_calls": [{"name": "get_a", "args": {"k": 1}}]},
            {"role": "tool", "content": "A-RESULT"},
            {"role": "ai", "content": "done"},
        ]
    )
    assert [(c.name, c.arguments, c.result) for c in calls] == [
        ("get_a", {"k": 1}, "A-RESULT"),
    ]
