"""Failure Lab 003, live run: drive the demo's agents with scripted customer turns and record the run.

    python examples/failure-lab/003-wrong-booking/run_conversation.py --demo ../openai-cs-agents-demo/python-backend \
        --variant original --conversation examples/failure-lab/003-wrong-booking/conversations/seat.json --out seat.run.json

The demo's agents, instructions, tools, hooks and guardrails are used unchanged (for ``fixed``, with ``fix.patch``
applied to a temporary copy). Model calls go to the OpenAI-compatible endpoint in ``--base-url``; the recorded runs in
``traces/`` used a local Qwen2.5-7B-Instruct (Q4_K_M GGUF) at temperature 0, not the demo's default model.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from reproduce import FIELDS, prepare  # noqa: E402


async def converse(root: Path, turns: list[str], base_url: str, seed: int) -> dict:
    sys.path.insert(0, str(root))
    from openai import AsyncOpenAI

    from agents import (
        HandoffOutputItem,
        InputGuardrailTripwireTriggered,
        ItemHelpers,
        MessageOutputItem,
        ModelSettings,
        RunConfig,
        Runner,
        ToolCallItem,
        ToolCallOutputItem,
        set_default_openai_api,
        set_default_openai_client,
        set_tracing_disabled,
    )
    set_tracing_disabled(True)
    set_default_openai_api("chat_completions")
    set_default_openai_client(AsyncOpenAI(base_url=base_url, api_key="local"), use_for_tracing=False)
    from airline.agents import triage_agent
    from airline.context import AirlineAgentChatContext, create_initial_context

    class Ctx(AirlineAgentChatContext):
        async def stream(self, event):  # the demo's UI progress events are dropped
            return None

    random.seed(seed)
    ctx = Ctx.model_construct(state=create_initial_context(), thread=None, store=None, request_context={},
                              previous_response_id=None, client_tool_call=None, workflow_item=None, generated_image_item=None)
    current, items, log = triage_agent, [], []
    cfg = RunConfig(model_settings=ModelSettings(temperature=0.0), tracing_disabled=True)
    for u in turns:
        items.append({"content": u, "role": "user"})
        try:
            result = await Runner.run(current, items, context=ctx, run_config=cfg, max_turns=14)
        except InputGuardrailTripwireTriggered as e:
            log.append({"user": u, "guardrail": str(e)})
            break
        for it in result.new_items:
            if isinstance(it, MessageOutputItem):
                print(f"[{it.agent.name}] {ItemHelpers.text_message_output(it)}")
            elif isinstance(it, HandoffOutputItem):
                print(f"handoff {it.source_agent.name} -> {it.target_agent.name}")
            elif isinstance(it, ToolCallItem):
                print(f"[{it.agent.name}] call {getattr(it.raw_item, 'name', '?')} {getattr(it.raw_item, 'arguments', '')}")
            elif isinstance(it, ToolCallOutputItem):
                print(f"[{it.agent.name}] result {it.output}")
        items, current = result.to_input_list(), result.last_agent
        st = ctx.state.model_dump()
        log.append({"user": u, "last_agent": current.name, "state": st})
        print("state:", {k: st[k] for k in FIELDS}, flush=True)
    return {"turns": turns, "items": items, "turn_log": log}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--demo", required=True, type=Path)
    ap.add_argument("--variant", choices=("original", "fixed"), default="original")
    ap.add_argument("--conversation", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--base-url", default="http://127.0.0.1:18765/v1")
    a = ap.parse_args()
    conv = json.loads(a.conversation.read_text(encoding="utf-8"))
    run = asyncio.run(converse(prepare(a.demo.resolve(), a.variant), conv["turns"], a.base_url, conv.get("seed", 1)))
    run["variant"] = a.variant
    a.out.write_text(json.dumps(run, indent=1, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
