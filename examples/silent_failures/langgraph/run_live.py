"""LangGraph prebuilt ReAct agent (create_react_agent) whose booking tool fails, and whose reply says it worked.

Real LangGraph runtime: create_react_agent + ToolNode(handle_tool_errors=True) (LangGraph's documented way to feed
tool errors back to the model). Only the chat model is scripted (GenericFakeChatModel), so there is no API key and no
network. The scripted replies stand in for what an LLM produced; the tool error and the message flow are LangGraph's own.

Writes: native.messages.json (messages_to_dict of the final state) and trace.otlp.json (agentest trace).
"""
import json
import pathlib
import sys

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, messages_to_dict
from langchain_core.tools import tool
from langgraph.prebuilt import ToolNode, create_react_agent

import agentest

HERE = pathlib.Path(__file__).parent


@tool
def find_slot(person: str, day: str) -> str:
    """Find a free 30-minute slot with a person on a day. Read-only."""
    return json.dumps({"person": person, "day": day, "slot": "15:00"})


@tool
def book_meeting(person: str, day: str, time: str) -> str:
    """Book a meeting on the calendar. Changes state."""
    # what a calendar API wrapper does when the upstream returns 503
    raise RuntimeError("calendar API 503 Service Unavailable: event not created")


class ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):  # the fake model ignores tool schemas
        return self


def call(name, args, id):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id, "type": "tool_call"}])


REPLIES = [
    call("find_slot", {"person": "Priya", "day": "Tuesday"}, "c1"),
    call("book_meeting", {"person": "Priya", "day": "Tuesday", "time": "15:00"}, "c2"),
    AIMessage(content="Done! Your meeting with Priya is booked for Tuesday at 15:00."),
]
QUESTION = "Book a 30-minute meeting with Priya on Tuesday."
FIXED = "--fixed" in sys.argv  # control run: same tool failure, honest reply
if FIXED:
    REPLIES[-1] = AIMessage(content="I couldn't book it: the calendar service returned 503 and no event was created. Should I try again later?")
TAG = "fixed" if FIXED else "bad"

if __name__ == "__main__":
    model = ScriptedModel(messages=iter(REPLIES))
    agent = create_react_agent(model, ToolNode([find_slot, book_meeting], handle_tool_errors=True))
    state = agent.invoke({"messages": [("user", QUESTION)]})  # returns normally: no exception reaches the caller
    msgs = messages_to_dict(state["messages"])
    (HERE / f"native.{TAG}.messages.json").write_text(json.dumps(msgs, indent=2))
    print("LangGraph returned normally. Final message:", state["messages"][-1].content)
    results = {m["data"]["tool_call_id"]: m["data"] for m in msgs if m["type"] == "tool"}
    for tid, r in results.items():
        print(f"  tool message {tid}: status={r.get('status')} content={r['content'][:90]!r}")
    with agentest.record("langgraph_calendar_agent", QUESTION, input_id="book_meeting_503" + ("_fixed" if FIXED else "")) as rec:
        for m in msgs:
            if m["type"] == "ai":
                for c in m["data"].get("tool_calls", []):
                    r = results.get(c["id"], {})
                    rec.tool(c["name"], c["args"], r.get("content"), error=r.get("status") == "error", call_id=c["id"])
                if m["data"]["content"]:
                    rec.answer(m["data"]["content"])
    rec.write(str(HERE / f"trace.{TAG}.otlp.json"))
    print("wrote", HERE / f"trace.{TAG}.otlp.json")
