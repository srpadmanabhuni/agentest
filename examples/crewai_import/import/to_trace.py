"""Map a recorded CrewAI run (its tasks' tool steps) to an agentest Episode.

Used by ``agentest std import --map examples/crewai_import/import/map.json``: the map selects
``"dialect": "file:to_trace.py"`` and agentest loads this file. Each native record is one crew run: a list of
tasks, each with the agent that ran it, the tool steps it took (``{"id", "tool", "arguments", "result",
"error"}``) and the task's output text. This file only maps fields, so it needs no ``crewai`` package, makes no
model or network call, and decides no verdicts.

CrewAI keeps tool calls in the agent's step log, not in the task output, so the built-in ``steps`` dialect (which
only reads task outputs) cannot see them; that is why this example ships its own small mapping.
"""


def to_trace(raw: dict, ep) -> None:
    for task in raw.get("trace") or []:
        if not isinstance(task, dict):
            continue
        for step in task.get("steps") or []:
            if not isinstance(step, dict):
                continue
            ep.add_tool(str(step.get("tool") or ""), arguments=step.get("arguments") or {},
                        result=step.get("result"), error=bool(step.get("error")),
                        call_id=str(step.get("id") or ""))
        if task.get("output"):
            ep.say(str(task["output"]), actor=str(task.get("agent") or ""))
