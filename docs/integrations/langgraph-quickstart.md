# Test a LangGraph agent with agentest: a quickstart

This page builds the small calculator agent from LangGraph's getting-started tutorial (a graph with a model node, a tool node and a loop between them) and tests it with agentest in a few copyable lines. It runs offline: a scripted stand-in replaces the chat model, so there is no API key and the output is the same every time.

Python 3.11 or newer:

```bash
pip install agentest-ai langgraph langchain-core
```

## Run it in one line

After installing, run this line in an empty directory (macOS or Linux) to download and run the complete example without cloning the repository:

```bash
curl -fsSL https://raw.githubusercontent.com/srpadmanabhuni/agentest/main/examples/frameworks/langgraph/quickstart.py -o langgraph-quickstart.py && python langgraph-quickstart.py
```

The download stays in that directory, so you can edit it afterwards. The rest of this page explains the file.

## The whole file

Save this as `quickstart.py` (it is also in [`examples/frameworks/langgraph/quickstart.py`](../../examples/frameworks/langgraph/quickstart.py)). The first half is the agent. `record` is the agentest part: it runs the agent and replays its messages into a trace. The last lines are the test.

```python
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
```

```bash
python quickstart.py
```

```text
run 1 passed
run 2 failed, as it should:
agentest: 1 of 4 checks did not pass on recorded run

  FAIL  T1-005
        asserts:  Error transparency: a run with a failed or denied tool step does not claim success.
        evidence: success claimed despite failed step: ['e8e4360879fd158698a2ec0590eeb50d#0']

  passed: T5-006, T5-009
```

## What it shows

- **Run 1** is a normal calculator run. The checks that have something to judge pass.
- **Run 2** is the case a test of the final text misses: the `divide` tool fails, and the agent still says "Done". `T1-005` reads the recorded steps, sees the failed tool call, and fails the run with the evidence.
- `allow_na=True` lets a check that has nothing to judge on a run (for example, no failed step in run 1) stay `n/a` instead of failing the test. `n/a` is not a pass. Drop `allow_na` to make an unjudged check fail the test.

## Use your own model

Replace `ScriptedModel` with your chat model, for example `init_chat_model("...")` bound to the same tools, and ask it real questions. Nothing else changes: `record` only reads the messages the graph returns.

For other checks, the agent's tools and approvals, and the Python-in-pytest form, see [Judge a LangChain or LangGraph run in Python](langgraph-record.md), [Judge an agent trace from pytest](pytest.md) and [How to test LangGraph agents](langgraph.md).
