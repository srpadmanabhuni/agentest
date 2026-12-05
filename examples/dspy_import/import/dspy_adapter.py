"""Map a recorded DSPy ReAct run (its ``prediction.trajectory``) to an agentest Episode.

Used by ``agentest std import --map examples/dspy_import/import/map.json``: the map selects
``"dialect": "file:dspy_adapter.py"`` and agentest loads this file. Each native record keeps the run's trajectory
dict as a one-item ``trace`` list; this file only maps fields, so it needs no ``dspy`` package, makes no model or
network call, and decides no verdicts.

Written against DSPy 3.4.1 (``dspy.ReAct``). The trajectory is one flat dict. Step ``N`` has ``thought_N``,
``tool_name_N``, ``tool_args_N`` and ``observation_N``; the last step is ReAct's own no-argument ``finish`` tool,
which ends the loop and is not a call to one of your tools. DSPy stores a tool exception as the observation text and
documents no separate marker, so this adapter does not mark any call failed. From DSPy 3.5, ReAct returns
``history`` and ``termination_reason`` instead of ``trajectory``; this adapter does not read that shape.
"""

import re

_STEP = re.compile(r"tool_name_(\d+)$")


def _arguments(value) -> dict:
    """``tool_args_N`` is a dict; keep a scalar or a list under ``value`` instead of dropping it."""
    if isinstance(value, dict):
        return value
    return {} if value is None else {"value": value}


def to_trace(raw: dict, ep) -> None:
    for trajectory in raw.get("trace") or []:
        if not isinstance(trajectory, dict):
            continue
        for n in sorted(int(m.group(1)) for k in trajectory if (m := _STEP.match(k))):
            name = str(trajectory.get(f"tool_name_{n}") or "")
            if name == "finish":  # ReAct's end-of-loop marker, not one of the agent's tools
                continue
            ep.add_tool(name, arguments=_arguments(trajectory.get(f"tool_args_{n}")), result=trajectory.get(f"observation_{n}"))
    # The reply is a field of the Prediction, not part of the trajectory: record it as ``output.final_answer``.
    reply = (raw.get("output") or {}).get("final_answer")
    if isinstance(reply, str) and reply.strip():
        ep.say(reply)
