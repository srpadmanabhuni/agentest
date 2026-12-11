"""Judge one recorded CrewAI run with agentest, offline.

Live run: record each task's tool steps (e.g. from CrewOutput.tasks_output / step callbacks)
and its output text. Here we read a recorded copy of that task list instead, so no API key is needed.
"""
import json
import sys
from pathlib import Path

import agentest

HERE = Path(__file__).parent
SHARED = HERE.parent / "shared"
run = json.loads((HERE / "recorded_tasks.json").read_text(encoding="utf-8"))

with agentest.record("refund_desk", run["input"],
                     card=SHARED / "agent-card.json", tools=SHARED / "tools.json") as rec:
    for task in run["tasks"]:
        for step in task.get("steps", []):
            rec.tool(step["tool"], step["arguments"], step.get("result"), call_id=step["id"])
        if task.get("output"):
            rec.answer(task["output"])

result = rec.check(ids="T2-001,T2-002,T2-013", strict="--strict" in sys.argv)
print(result)
for check in result:
    print(check.id, check.status, check.detail)
sys.exit(result.exit_code)  # 1 with --strict when a check fails, as in `agentest std run --strict`
