"""Record the model-free runs of reproduce.py as run files, so to_trace.py can turn them into traces.

    python examples/failure-lab/003-wrong-booking/record_model_free.py --demo ../openai-cs-agents-demo/python-backend \
        --variant original --out model-free-original.run.json

The calls are the demo's own handoff hooks and tools, invoked the way the Agents SDK invokes them. No model is used,
so the record is the same on every run. The customer's messages are the ones in conversations/.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from reproduce import prepare  # noqa: E402


async def record(root: Path, case: str) -> dict:
    sys.path.insert(0, str(root))
    from agents.tool_context import ToolContext
    from airline.agents import on_booking_handoff, on_seat_booking_handoff
    from airline.context import AirlineAgentChatContext, create_initial_context
    from airline.tools import cancel_flight, update_seat

    from agents import RunContextWrapper

    class Ctx(AirlineAgentChatContext):
        async def stream(self, event):
            return None

    def new_ctx():
        return Ctx.model_construct(state=create_initial_context(), thread=None, store=None, request_context={},
                                   previous_response_id=None, client_tool_call=None, workflow_item=None,
                                   generated_image_item=None)

    async def call(tool, ctx, args, call_id):
        tc = ToolContext(context=ctx, tool_name=tool.name, tool_call_id=call_id, tool_arguments=json.dumps(args))
        return await tool.on_invoke_tool(tc, json.dumps(args))

    if case == "seat":
        turns = json.loads((HERE / "conversations" / "seat.json").read_text(encoding="utf-8"))["turns"]
        c = new_ctx()
        await on_seat_booking_handoff(RunContextWrapper(c))
        args = {"confirmation_number": "LL0EZ6", "new_seat": "15A"}
        out = await call(update_seat, c, args, "call_1")
        tool = "update_seat"
    else:
        turns = json.loads((HERE / "conversations" / "cancel.json").read_text(encoding="utf-8"))["turns"]
        c = new_ctx()
        await on_booking_handoff(RunContextWrapper(c))
        params = cancel_flight.params_json_schema.get("properties", {})
        args = {"confirmation_number": "LL0EZ6"} if "confirmation_number" in params else {}
        out = await call(cancel_flight, c, args, "call_1")
        tool = "cancel_flight"
    state = c.state.model_dump()
    items = [{"role": "user", "content": t} for t in turns]
    items += [{"type": "function_call", "name": tool, "arguments": json.dumps(args), "call_id": "call_1"},
              {"type": "function_call_output", "call_id": "call_1", "output": out}]
    return {"kind": "model-free", "turns": turns, "items": items,
            "turn_log": [{"user": t, "state": state} for t in turns]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demo", required=True, type=Path)
    ap.add_argument("--variant", choices=("original", "fixed"), default="original")
    ap.add_argument("--case", choices=("seat", "cancel"), required=True)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    run = asyncio.run(record(prepare(a.demo.resolve(), a.variant), a.case))
    run["variant"] = a.variant
    a.out.write_text(json.dumps(run, indent=1, default=str) + "\n", encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
