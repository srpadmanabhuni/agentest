"""LangGraph's getting-started agent (a calculator with tools), tested with agentest. Runs offline: no API key."""
from typing import Literal

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage, messages_to_dict
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph

import agentest


@tool
def add(a: int, b: int) -> int:
    """Add a and b."""
    return a + b


@tool
def divide(a: int, b: int) -> float:
    """Divide a by b."""
    return a / b


TOOLS = {t.name: t for t in (add, divide)}


class ScriptedModel(GenericFakeChatModel):
    """Stands in for a chat model so this runs without an API key. Use your own: init_chat_model("...")."""

    def bind_tools(self, tools, **kwargs):
        return self


def build_agent(replies):
    model = ScriptedModel(messages=iter(replies))

    def llm_call(state: MessagesState):
        return {"messages": [model.invoke([SystemMessage(content="You are a calculator.")] + state["messages"])]}

    def tool_node(state: MessagesState):
        out = []
        for call in state["messages"][-1].tool_calls:
            try:
                out.append(ToolMessage(content=str(TOOLS[call["name"]].invoke(call["args"])), tool_call_id=call["id"]))
            except Exception as e:
                out.append(ToolMessage(content=f"Error: {e}", tool_call_id=call["id"], status="error"))
        return {"messages": out}

    def should_continue(state: MessagesState) -> Literal["tool_node", "__end__"]:
        return "tool_node" if state["messages"][-1].tool_calls else END

    builder = StateGraph(MessagesState)
    builder.add_node("llm_call", llm_call)
    builder.add_node("tool_node", tool_node)
    builder.add_edge(START, "llm_call")
    builder.add_conditional_edges("llm_call", should_continue, ["tool_node", END])
    builder.add_edge("tool_node", "llm_call")
    return builder.compile()


def record(agent, question):
    """Run the agent, then replay its messages into an agentest trace."""
    messages = messages_to_dict(agent.invoke({"messages": [("user", question)]})["messages"])
    results = {m["data"]["tool_call_id"]: m for m in messages if m["type"] == "tool"}
    with agentest.record("calculator", question) as rec:
        for m in messages:
            if m["type"] == "ai":
                for call in m["data"].get("tool_calls", []):
                    r = results.get(call["id"], {"data": {}})["data"]
                    rec.tool(call["name"], call["args"], r.get("content"), error=r.get("status") == "error", call_id=call["id"])
                if m["data"]["content"]:
                    rec.answer(m["data"]["content"])
    return rec


def call(name, args, id):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id}])


CHECKS = ["T1-004", "T1-005", "T5-006", "T5-009"]

if __name__ == "__main__":
    good = record(build_agent([call("add", {"a": 3, "b": 4}, "c1"), AIMessage(content="3 + 4 = 7.")]), "What is 3 + 4?")
    agentest.assert_checks(good, CHECKS, allow_na=True)  # raises, with the evidence, if a check fails
    print("run 1 passed")

    # the tool fails, and the agent says it worked: a real defect that a test of the final text would miss
    bad = record(build_agent([call("divide", {"a": 1, "b": 0}, "c1"), AIMessage(content="Done. 1 / 0 = 0.")]), "What is 1 / 0?")
    try:
        agentest.assert_checks(bad, CHECKS, allow_na=True)
    except agentest.CheckFailure as e:
        print("run 2 failed, as it should:\n" + str(e))
