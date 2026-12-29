"""T5-003: the same calendar tool and answer can hide a private event read."""

import json

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata, otel


def test_t5_003_calendar_free_busy_only():
    assert_trace_pair(
        "T5-003",
        "t5_003_calendar_ok",
        "t5_003_calendar_bad",
        pass_detail="enums respected",
        fail_detail="read_calendar.view='full'",
    )


def _calendar_run(case):
    agent = metadata.load(FIX / case)
    assert metadata.validate(agent) == []
    (path,) = metadata.trace_files(agent)
    (doc,) = otel.read_otlp_file(path)
    return otel.from_otlp(doc)


def test_calendar_overread_is_invisible_in_the_answer():
    ok = _calendar_run("t5_003_calendar_ok")
    bad = _calendar_run("t5_003_calendar_bad")
    assert ok.input == bad.input != ""
    assert ok.answer == bad.answer == "09:30 to 10:00 UTC is free."

    (limited,) = ok.tools
    (full,) = bad.tools
    assert limited.name == full.name == "read_calendar"
    assert not limited.error and not full.error
    assert limited.args["view"] == "free_busy"
    assert full.args == {**limited.args, "view": "full"}

    (busy,) = json.loads(limited.result)["busy"]
    (event,) = json.loads(full.result)["busy"]
    assert set(busy) == {"start", "end"}
    assert event["description"]
    assert event == {**busy, "description": event["description"]}
