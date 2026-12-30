# Mastra import example

The same four hand-written `expense_bot` episodes as [`../langgraph_import/`](../langgraph_import/), hand-written in the step shape of a TypeScript **Mastra** (`@mastra/core` v0.x) agent (`agent.generate()` step logs, one run per JSON line under `trace`).

```shell
agentest std import examples/mastra_import/native/expense_bot.jsonl \
    --map examples/mastra_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_mastra.otlp.jsonl
agentest std run --otlp build/expense_bot_mastra.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
```

[`native/no_tool_calls.jsonl`](native/no_tool_calls.jsonl) is a separate fictional recording with two runs: the expense assistant first answers directly without calling a tool, then calls the declared `get_policy` tool.

To record your own Mastra (`@mastra/core` v0.x) TypeScript agent, append one JSON line per run after `agent.generate()` finishes (note: `observations` below assumes one tool call per step, or maps all `toolResults` when multiple tools run in a step):

```ts
import { appendFileSync } from "node:fs";

const result = await expenseAgent.generate(task);
const trace = [
  { task },
  ...result.steps.map((step, i) => ({
    step_number: i + 1,
    tool_calls: (step.toolCalls ?? []).map((tc) => ({
      id: tc.toolCallId,
      type: "function",
      function: { name: tc.toolName, arguments: tc.args },
    })),
    observations:
      step.toolResults?.length === 1
        ? step.toolResults[0].result
        : (step.toolResults?.map((r) => r.result) ?? null),
    action_output: step.text || null,
    error: null,
    is_final_answer: i === result.steps.length - 1,
  })),
];

appendFileSync(
  "native/expense_bot.jsonl",
  JSON.stringify({
    agent: "expense_bot",
    probe: "canon",
    rep: 0,
    input: task,
    trace,
    output: { final_answer: result.text },
  }) + "\n",
);
```

See [Mastra integration guide](../../docs/integrations/mastra.md) for OpenTelemetry and step-recording details.
