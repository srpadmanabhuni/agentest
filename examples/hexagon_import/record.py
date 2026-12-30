"""Optional local round trip of the four synthetic cases. No tool is executed."""

import json
from pathlib import Path
from uuid import uuid4


def read_trace(client, run_id):
    """Export one completed job from the local expense demo, in ledger order."""
    run = client.external_run(run_id)
    if run["executor"] != "expense-demo" or run["state"] != "completed":
        raise ValueError("expected a completed expense-demo run")
    trace = []
    cursor = "0"
    while int(cursor) < int(run["last_id"]):
        events = client.external_events(run_id, after=cursor)["events"]
        if not events or int(events[-1]["id"]) <= int(cursor):
            raise ValueError("incomplete event history")
        for event in events:
            if event["type"] in {"expense.call", "expense.result", "expense.reply"}:
                trace.append({"type": event["type"], "data": event["data"]})
        cursor = events[-1]["id"]
    if not trace:
        raise ValueError("no expense events recorded")
    return trace


def record(client, case):
    run = client.track("expense-demo", uuid4().hex)
    run.claim()
    for i, event in enumerate(case["trace"]):
        run.emit(f"step/{i}", event["type"], event["data"])
    run.finish("completed")

    trace = read_trace(client, run.id)
    if trace != case["trace"]:
        raise ValueError("incomplete or changed expense trace")
    return {**case, "trace": trace}


if __name__ == "__main__":
    from hexagon import Hexagon

    client = Hexagon.local()
    path = Path(__file__).parent / "native" / "expense_bot.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines():
        print(json.dumps(record(client, json.loads(line))))
