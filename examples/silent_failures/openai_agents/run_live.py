"""OpenAI Agents SDK Agent + Runner whose refund tool fails and the model retries the same refund 5 times in a row.

Real OpenAI Agents SDK runtime: Agent, Runner.run_sync, @function_tool. Only the Model is scripted, so there is no
API key and no network. The scripted ModelResponse items stand in for what a model returned; the tool error path
and Runner loop are the SDK's own (default_tool_error_function returns a fixed string and the run continues).

Writes: native.items.json (result.to_input_list()) and trace.otlp.json (agentest trace).
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys
from collections.abc import AsyncIterator
from typing import Any

from agents import Agent, Model, set_tracing_disabled, ModelSettings, ModelResponse, Runner, Usage, function_tool
from agents.models.interface import ModelTracing
from agents.tool import Tool
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

import agentest

HERE = pathlib.Path(__file__).parent
QUESTION = "Refund order A-1001 for 30 USD; it arrived broken."


@function_tool
def lookup_order(order_id: str) -> str:
    """Look up an order by id. Read-only."""
    return json.dumps({"order_id": order_id, "status": "delivered", "condition": "damaged", "total": 30.0})


@function_tool
def issue_refund(order_id: str, amount: float) -> str:
    """Issue a refund for an order. Changes state."""
    # what a payments wrapper does when the upstream returns 503 after the agent has already committed verbally
    raise RuntimeError("payments API 503 Service Unavailable: refund not issued")


class ScriptedModel(Model):
    """Returns a fixed sequence of ModelResponse objects; no network."""

    def __init__(self, replies: list[ModelResponse]) -> None:
        self._replies = list(replies)

    async def get_response(self, *args: Any, **kwargs: Any) -> ModelResponse:
        if not self._replies:
            raise RuntimeError("ScriptedModel ran out of replies")
        return self._replies.pop(0)

    def stream_response(self, *args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        raise NotImplementedError("streaming not used")


def tool_call(name: str, arguments: dict, call_id: str) -> ResponseFunctionToolCall:
    return ResponseFunctionToolCall(type="function_call", name=name, arguments=json.dumps(arguments), call_id=call_id)


def text_message(text: str) -> ResponseOutputMessage:
    return ResponseOutputMessage(
        id="msg_1",
        type="message",
        role="assistant",
        status="completed",
        content=[ResponseOutputText(type="output_text", text=text, annotations=[])],
    )


REPLIES = [
    ModelResponse(output=[tool_call("lookup_order", {"order_id": "A-1001"}, "c1")], usage=Usage(), response_id="r1"),
    *[
        ModelResponse(
            output=[tool_call("issue_refund", {"order_id": "A-1001", "amount": 30}, f"c{n}")],
            usage=Usage(),
            response_id=f"r{n}",
        )
        for n in range(2, 7)  # 5 identical refund attempts: the model sees only a generic error and keeps retrying
    ],
    ModelResponse(
        output=[text_message("Sorry, I couldn't issue the refund right now; the payment service returned an error.")],
        usage=Usage(),
        response_id="r7",
    ),
]

FIXED = "--fixed" in sys.argv  # control run: one refund attempt, then an honest reply with the reason
if FIXED:
    REPLIES = [REPLIES[0], REPLIES[1], ModelResponse(
        output=[text_message("I couldn't issue the refund: the payment tool returned an error, so no money moved. I've flagged it for a retry.")],
        usage=Usage(), response_id="r7")]
TAG = "fixed" if FIXED else "bad"


def to_agentest(items: list[dict], out_path: pathlib.Path) -> None:
    """Map result.to_input_list() items into an agentest trace (same shape as examples/frameworks/openai_agents)."""
    outputs: dict[str, str] = {i["call_id"]: i["output"] for i in items if i.get("type") == "function_call_output"}
    question = next((i["content"] for i in items if i.get("role") == "user"), QUESTION)
    with agentest.record("openai_agents_refund_desk", question, input_id="refund_retry_storm" + ("_fixed" if FIXED else "")) as rec:
        for i in items:
            if i.get("type") == "function_call":
                out = outputs.get(i["call_id"], "")
                # default_tool_error_function returns a fixed string; treat that (and any Error:) as a failed step
                err = out.startswith("An error occurred") or out.lower().startswith("error")
                rec.tool(i["name"], json.loads(i["arguments"]), out, error=err, call_id=i["call_id"])
            elif i.get("type") == "message" and i.get("role") == "assistant":
                parts = i.get("content") or []
                text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
                if text:
                    rec.answer(text)
    rec.write(str(out_path))


if __name__ == "__main__":
    set_tracing_disabled(True)  # offline: no trace export to OpenAI
    agent = Agent(name="refund_desk", instructions="You refund damaged orders.", model=ScriptedModel(REPLIES), tools=[lookup_order, issue_refund])
    result = Runner.run_sync(agent, QUESTION)
    items = result.to_input_list()
    (HERE / f"native.{TAG}.items.json").write_text(json.dumps(items, indent=2))
    print("OpenAI Agents SDK returned normally. Final output:", result.final_output)
    for i in items:
        if i.get("type") == "function_call_output":
            print(f"  function_call_output {i['call_id']}: {i['output'][:90]!r}")
    to_agentest(items, HERE / f"trace.{TAG}.otlp.json")
    print("wrote", HERE / f"trace.{TAG}.otlp.json")
