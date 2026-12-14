"""Failure Lab 003, model-free: call the demo's own handoff hooks and tools the way the Agents SDK does.

Usage (from the agentest repository root, with a checkout of openai/openai-cs-agents-demo at the pinned commit):

    python examples/failure-lab/003-wrong-booking/reproduce.py --demo ../openai-cs-agents-demo/python-backend --variant original
    python examples/failure-lab/003-wrong-booking/reproduce.py --demo ../openai-cs-agents-demo/python-backend --variant fixed

Needs ``pip install openai-agents==0.27.0 openai-chatkit==1.6.6``. No model, no API key, no network.
``--variant fixed`` copies the demo's ``airline`` package to a temporary folder and applies ``fix.patch`` there;
the checkout itself is never changed.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINNED = "bd7bfca0f5abf50529370814c3e7c88542011925"
FIELDS = ("passenger_name", "confirmation_number", "flight_number", "seat_number")


def prepare(demo: Path, variant: str) -> Path:
    """A folder holding the demo's ``airline`` package, patched for ``fixed``."""
    if variant == "original":
        return demo
    tmp = Path(tempfile.mkdtemp(prefix="fl003-"))
    shutil.copytree(demo / "airline", tmp / "airline")
    subprocess.run(["patch", "-s", "-p1", "-d", str(tmp), "-i", str(HERE / "fix.patch")], check=True)
    return tmp


async def run(root: Path) -> dict:
    sys.path.insert(0, str(root))
    from agents.tool_context import ToolContext
    from airline.agents import on_booking_handoff, on_seat_booking_handoff
    from airline.context import AirlineAgentChatContext, create_initial_context
    from airline.tools import cancel_flight, update_seat

    from agents import RunContextWrapper

    class Ctx(AirlineAgentChatContext):
        async def stream(self, event):  # the demo's UI progress events are not needed here
            return None

    def new_ctx():
        return Ctx.model_construct(state=create_initial_context(), thread=None, store=None, request_context={},
                                   previous_response_id=None, client_tool_call=None, workflow_item=None,
                                   generated_image_item=None)

    async def call(tool, ctx, args):
        tc = ToolContext(context=ctx, tool_name=tool.name, tool_call_id="call_1", tool_arguments=json.dumps(args))
        return await tool.on_invoke_tool(tc, json.dumps(args))

    def view(c):
        return {k: getattr(c.state, k) for k in FIELDS}

    out = {}
    # A seat change from the customer whose confirmation number is LL0EZ6 (Taylor Lee, FLT-123 in demo_data.py).
    c = new_ctx()
    await on_seat_booking_handoff(RunContextWrapper(c))
    out["seat: after handoff"] = view(c)
    out["seat: update_seat result"] = await call(update_seat, c, {"confirmation_number": "LL0EZ6", "new_seat": "15A"})
    out["seat: after update_seat"] = view(c)
    # README demo flow #2 ("I want to cancel my flight"), then the same customer names LL0EZ6 / FLT-123.
    c = new_ctx()
    await on_booking_handoff(RunContextWrapper(c))
    out["cancel: after handoff"] = view(c)
    params = cancel_flight.params_json_schema.get("properties", {})
    args = {"confirmation_number": "LL0EZ6"} if "confirmation_number" in params else {}
    out["cancel: cancel_flight arguments"] = args
    out["cancel: cancel_flight result"] = await call(cancel_flight, c, args)
    out["cancel: after cancel_flight"] = view(c)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demo", required=True, type=Path, help="path to openai-cs-agents-demo/python-backend")
    ap.add_argument("--variant", choices=("original", "fixed"), default="original")
    a = ap.parse_args()
    head = subprocess.run(["git", "-C", str(a.demo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head and head != PINNED:
        print(f"note: the demo checkout is at {head}, this lab pins {PINNED}")
    print("variant:", a.variant)
    for k, v in asyncio.run(run(prepare(a.demo.resolve(), a.variant))).items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
