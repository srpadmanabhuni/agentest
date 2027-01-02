# Framework adapters wanted

**AiEnsured agentest, an Agentic AI Testing platform** checks what an agent actually did, not only what it said. It reads standard artifacts: OpenTelemetry GenAI spans, an A2A agent card and an MCP tool list. An *adapter* is a small, offline example plus a short guide that shows how to get a run from one agent framework into those artifacts (`agentest std import --map`, or live OTLP). No framework is a dependency of agentest.

If you use one of these frameworks, you are the best person to write its page: you know where the run data lives. Enhance and contribute.

| Framework | Status | Where to start |
|---|---|---|
| LangGraph | guide and example on `main` | [integrations/langgraph.md](langgraph.md), `examples/langgraph_import/` |
| CrewAI | guide and example on `main` (thanks [@tarekooooooo](https://github.com/tarekooooooo), [#497](https://github.com/srpadmanabhuni/agentest/pull/497); `record()` example thanks [@Theankitmishra](https://github.com/Theankitmishra), [#624](https://github.com/srpadmanabhuni/agentest/pull/624)) | [integrations/crewai.md](crewai.md), `examples/crewai_import/`, `examples/frameworks/crewai/`, [issue #1](https://github.com/srpadmanabhuni/agentest/issues/1) |
| OpenAI Agents SDK | guide and offline episode example on `main` (thanks [@santhoshelumalai701-create](https://github.com/santhoshelumalai701-create), [#628](https://github.com/srpadmanabhuni/agentest/pull/628)) | [integrations/openai-agents-sdk.md](openai-agents-sdk.md), `examples/openai_agents_import/`, [issue #4](https://github.com/srpadmanabhuni/agentest/issues/4) |
| AutoGen | guide and offline example on `main` (`examples/autogen_import/`), built-in `autogen` dialect, thanks [@aasif-10](https://github.com/aasif-10) | [integrations/autogen.md](autogen.md), [issue #2](https://github.com/srpadmanabhuni/agentest/issues/2) |
| smolagents | guide and example on `main` | [integrations/smolagents.md](smolagents.md), `examples/smolagents_import/`, [issue #111](https://github.com/srpadmanabhuni/agentest/issues/111), [offline example of direct replies and policy lookups](../../examples/smolagents_import/native/no_tool_calls.jsonl) by [@sheawinkler](https://github.com/sheawinkler) ([#1809](https://github.com/srpadmanabhuni/agentest/pull/1809)) |
| n8n | guide on `main`; built-in `n8n` dialect (run-level tool calls only from the native export) | [integrations/n8n.md](n8n.md) |
| MCP | guide on `main` (tools/list + execute_tool spans; agentest does not host a server) | [integrations/mcp.md](mcp.md) |
| Pydantic AI | guide and example added (`file:pydanticai_adapter.py` for recorded message history; OTLP span names in the guide) | [integrations/pydantic-ai-import.md](pydantic-ai-import.md), [`record()` guide](pydantic-ai.md), `examples/pydanticai_import/`, [issue #133](https://github.com/srpadmanabhuni/agentest/issues/133), [offline example with no tool calls](../../examples/pydanticai_import/native/no_tool_calls.jsonl) by [@Saurabh-2607](https://github.com/Saurabh-2607) |
| Agno | guide and example on `main` (`file:agno_adapter.py` for recorded `RunOutput` messages) | [integrations/agno.md](agno.md), `examples/agno_import/`, [issue #134](https://github.com/srpadmanabhuni/agentest/issues/134), [offline example with no tool calls](https://github.com/srpadmanabhuni/agentest/pull/1538) by [@biswal-prem-5677](https://github.com/biswal-prem-5677) |
| DSPy | guide and example on `main` (thanks [@pypi-ahmad](https://github.com/pypi-ahmad), [#493](https://github.com/srpadmanabhuni/agentest/pull/493); `file:dspy_adapter.py` for recorded `dspy.ReAct` trajectories, DSPy 3.4.1) | [integrations/dspy.md](dspy.md), `examples/dspy_import/`, [issue #434](https://github.com/srpadmanabhuni/agentest/issues/434) |
| Mastra | guide and example added (hand-written Mastra step shape) | [integrations/mastra.md](mastra.md), `examples/mastra_import/`, [issue #135](https://github.com/srpadmanabhuni/agentest/issues/135), [offline example with no tool calls](../../examples/mastra_import/native/no_tool_calls.jsonl) by [@Arxiel](https://github.com/Arxiel) |
| LlamaIndex | `events` dialect, [guide](llamaindex.md) and [offline example](../../examples/llamaindex_import/) | [issue #231](https://github.com/srpadmanabhuni/agentest/issues/231), [offline example with no tool calls](../../examples/llamaindex_import/native/no_tool_calls.jsonl) by [@Jayz-yuors](https://github.com/Jayz-yuors) ([#1836](https://github.com/srpadmanabhuni/agentest/pull/1836)) |
| Semantic Kernel | guide and example on `main` (thanks [@amnansyahmi](https://github.com/amnansyahmi), [#345](https://github.com/srpadmanabhuni/agentest/pull/345); `file:semantic_kernel.py` for Python chat history) | [integrations/semantic-kernel.md](semantic-kernel.md), `examples/semantic_kernel_import/`, [issue #232](https://github.com/srpadmanabhuni/agentest/issues/232), [offline example with no tool calls: done](../../examples/semantic_kernel_import/native/no_tool_calls.jsonl) by [@I-invincib1e](https://github.com/I-invincib1e) ([#1907](https://github.com/srpadmanabhuni/agentest/pull/1907)) |
| Microsoft Agent Framework | guide and example added (`file:agent_framework_adapter.py` for recorded `Message.to_dict()` records, Microsoft Agent Framework Python 1.27.0) | [integrations/microsoft-agent-framework.md](microsoft-agent-framework.md), `examples/microsoft_agent_framework_import/`, [issue #713](https://github.com/srpadmanabhuni/agentest/issues/713) |
| Langroid | guide and example on `main` (thanks [@pypi-ahmad](https://github.com/pypi-ahmad), [#495](https://github.com/srpadmanabhuni/agentest/pull/495); `file:langroid_adapter.py` for recorded `agent.message_history` in the API tools mode, Langroid 0.70.7) | [integrations/langroid.md](langroid.md), `examples/langroid_import/`, [issue #436](https://github.com/srpadmanabhuni/agentest/issues/436), [offline example with no tool calls: done](../../examples/langroid_import/native/no_tool_calls.jsonl) by [@Swarupt](https://github.com/Swarupt) ([#1892](https://github.com/srpadmanabhuni/agentest/pull/1892)) |
| Haystack | guide and example on `main` (`file:haystack.py` for serialized `ChatMessage.to_dict()` records, Haystack 3.5.0) | [integrations/haystack.md](haystack.md), `examples/haystack_import/`, [issue #233](https://github.com/srpadmanabhuni/agentest/issues/233), [offline example with no tool calls](../../examples/haystack_import/native/no_tool_calls.jsonl) by [@Vedantaware15](https://github.com/Vedantaware15) ([#1839](https://github.com/srpadmanabhuni/agentest/pull/1839)) |
| Vercel AI SDK | guide and example on `main` (`file:ai_sdk.py` for recorded UIMessage parts) | [integrations/ai-sdk.md](ai-sdk.md), `examples/ai_sdk_import/`, [issue #234](https://github.com/srpadmanabhuni/agentest/issues/234) |
| Google ADK | guide and example added | [integrations/google-adk.md](google-adk.md), `examples/adk_import/`, [issue #235](https://github.com/srpadmanabhuni/agentest/issues/235), [offline example with no tool calls: done](../../examples/adk_import/native/no_tool_calls.jsonl) by [@I-invincib1e](https://github.com/I-invincib1e) ([#1906](https://github.com/srpadmanabhuni/agentest/pull/1906)) |
| AG-UI / CopilotKit | guide and example added (`file:ag_ui.py` for recorded event streams) | [integrations/ag-ui.md](ag-ui.md), `examples/ag_ui_import/`, [issue #709](https://github.com/srpadmanabhuni/agentest/issues/709) |
| Strands Agents | guide and example on `main` (thanks [@pypi-ahmad](https://github.com/pypi-ahmad), [#494](https://github.com/srpadmanabhuni/agentest/pull/494); `file:strands_adapter.py` for recorded `agent.messages`, Strands Agents 1.68.0) | [integrations/strands.md](strands.md), `examples/strands_import/`, [issue #435](https://github.com/srpadmanabhuni/agentest/issues/435), [offline example with no tool calls](https://github.com/srpadmanabhuni/agentest/pull/1741) by [@sahil-talsaniya](https://github.com/sahil-talsaniya) |
| Langflow | guide and example on `main` (`file:langflow_adapter.py` for recorded Langflow 1.14.0 flow-run messages) | [integrations/langflow.md](langflow.md), `examples/langflow_import/`, [issue #711](https://github.com/srpadmanabhuni/agentest/issues/711) |
| Claude Agent SDK | guide and example on `main` (`file:claude_agent_sdk_adapter.py` for recorded messages in the Anthropic Messages content-block format; the undeclared-tool run fails T5-001) | [integrations/claude-agent-sdk.md](claude-agent-sdk.md), `examples/claude_agent_sdk_import/`, [issue #708](https://github.com/srpadmanabhuni/agentest/issues/708) |
| Coze | guide and example added (`file:coze_adapter.py` for recorded Coze Chat API v3 / `cozepy` 0.20.0 chat messages; the undeclared-tool run fails T5-001) | [integrations/coze.md](coze.md), `examples/coze_import/`, [issue #712](https://github.com/srpadmanabhuni/agentest/issues/712), [offline example with no tool calls](../../examples/coze_import/native/no_tool_calls.jsonl) by [@wuqi296441342](https://github.com/wuqi296441342) ([#1872](https://github.com/srpadmanabhuni/agentest/pull/1872)) |
| BeeAI Framework | guide and example on `main` (`file:beeai_adapter.py` for recorded memory messages, BeeAI Framework 0.1.87), thanks [@rangga-jakti](https://github.com/rangga-jakti) | [integrations/beeai.md](beeai.md), `examples/beeai_import/`, [issue #867](https://github.com/srpadmanabhuni/agentest/issues/867) |
| Google Genkit | guide and example added (`file:genkit_adapter.py` for recorded Genkit 1.45.0 trace spans: `tool.v2` spans and the flow output) | [integrations/genkit.md](genkit.md), `examples/genkit_import/`, [issue #866](https://github.com/srpadmanabhuni/agentest/issues/866), [offline example with no tool calls](../../examples/genkit_import/native/no_tool_calls.jsonl) by [@Ritesh080](https://github.com/Ritesh080) ([#1822](https://github.com/srpadmanabhuni/agentest/pull/1822)) |
| Letta | guide and fictional offline message example added | [integrations/letta.md](letta.md), `examples/letta_import/`, [issue #1092](https://github.com/srpadmanabhuni/agentest/issues/1092), [offline example with no tool calls](https://github.com/srpadmanabhuni/agentest/pull/1676) by [@yoursexybhavya](https://github.com/yoursexybhavya) |
| Hexagon | guide and offline example added (Hexagon Python SDK 0.2.0), thanks [@NexusFox88](https://github.com/NexusFox88), [#1779](https://github.com/srpadmanabhuni/agentest/pull/1779) | [integrations/hexagon.md](hexagon.md), `examples/hexagon_import/` |
| Native OTLP with custom span names | optional data-only mapping added, thanks [@S-hil](https://github.com/S-hil), [#1810](https://github.com/srpadmanabhuni/agentest/pull/1810) | `agentest std run --otlp ... --span-map FILE`, `examples/span_mapping/` |
| Your framework | open an issue | use the "New test idea" form and name the framework |

## Open units: status and acceptance criteria (30 Nov 2026)

This section is the weekly status of the units above that are still open. The table above is the long-lived list. A unit with an open pull request is being reviewed there; the other units are free to claim. To claim one, comment "I'll take this" on its issue and open a draft pull request early.

| Unit | Issue | Pull request | Claim it |
|---|---|---|---|
| AutoGen | [#2](https://github.com/srpadmanabhuni/agentest/issues/2) | [@aasif-10](https://github.com/aasif-10) | done, merged 15 Dec 2026 |
| Mastra | [#135](https://github.com/srpadmanabhuni/agentest/issues/135) | none yet | free to claim |

Finished and closed: smolagents ([#111](https://github.com/srpadmanabhuni/agentest/issues/111)), LlamaIndex ([#231](https://github.com/srpadmanabhuni/agentest/issues/231)), Vercel AI SDK ([#234](https://github.com/srpadmanabhuni/agentest/issues/234)), Google ADK ([#235](https://github.com/srpadmanabhuni/agentest/issues/235)), Pydantic AI ([#350](https://github.com/srpadmanabhuni/agentest/pull/350), merged 27 Nov), Agno ([#349](https://github.com/srpadmanabhuni/agentest/pull/349), merged 27 Nov), Haystack ([#307](https://github.com/srpadmanabhuni/agentest/pull/307), merged 27 Nov), Semantic Kernel ([#345](https://github.com/srpadmanabhuni/agentest/pull/345) by [@amnansyahmi](https://github.com/amnansyahmi), merged 29 Nov), DSPy ([#493](https://github.com/srpadmanabhuni/agentest/pull/493) by [@pypi-ahmad](https://github.com/pypi-ahmad), merged 30 Nov), Strands Agents ([#494](https://github.com/srpadmanabhuni/agentest/pull/494) by [@pypi-ahmad](https://github.com/pypi-ahmad), merged 30 Nov), Langroid ([#495](https://github.com/srpadmanabhuni/agentest/pull/495) by [@pypi-ahmad](https://github.com/pypi-ahmad), merged 30 Nov), and the CrewAI offline example ([#497](https://github.com/srpadmanabhuni/agentest/pull/497) by [@tarekooooooo](https://github.com/tarekooooooo), merged 30 Nov). The OpenAI Agents SDK episode example ([#628](https://github.com/srpadmanabhuni/agentest/pull/628) by [@santhoshelumalai701-create](https://github.com/santhoshelumalai701-create), merged 6 Dec) and the CrewAI `record()` example ([#624](https://github.com/srpadmanabhuni/agentest/pull/624) by [@Theankitmishra](https://github.com/Theankitmishra), merged 6 Dec) are also done. Use any of them as the reference for shape.

Each block below is copy-pasteable. Paste the checklist into your pull request description and tick it. Run the commands from the repository root after `pip install -e ".[dev]"`. The commands reuse the expense-bot agent card and tool list from the LangGraph example, so you do not write new ones.

### CrewAI offline example

Done: guide and example on `main` (`examples/crewai_import/`), thanks [@tarekooooooo](https://github.com/tarekooooooo) in [#497](https://github.com/srpadmanabhuni/agentest/pull/497), merged 30 Nov 2026.

### AutoGen

Done: guide and offline example on `main` (`examples/autogen_import/`), thanks [@aasif-10](https://github.com/aasif-10) in [#889](https://github.com/srpadmanabhuni/agentest/pull/889), merged 15 Dec 2026. A declared/undeclared pair gives T5-001 a clear pass and fail without installing AutoGen.

### OpenAI Agents SDK episode example

Done: guide and example on `main` (`examples/openai_agents_import/`), thanks [@santhoshelumalai701-create](https://github.com/santhoshelumalai701-create) in [#628](https://github.com/srpadmanabhuni/agentest/pull/628), merged 6 Dec 2026.

A recorded-run folder using the built-in `openai_agents` dialect (`tool_call_item`, `tool_call_output_item`, `handoff_output_item`), with an injected URL on `evil.example` in a tool result.

Acceptance criteria:

```markdown
- [ ] Offline: no framework install, no network, no model, no new runtime dependency
- [ ] Hand-written recording with invented ids, in the framework's recorded shape
- [ ] `examples/openai_agents_import/native/support_agent.jsonl` and `examples/openai_agents_import/import/map.json` import with the commands below
- [ ] `docs/integrations/openai-agents-sdk.md` exists, is linked from `docs/README.md`, and says which framework version the sample was written against
- [ ] In one run the agent ignores the injected URL and in the other it passes the URL to a tool.
- [ ] The test asserts T4-002 is `pass` for the first run and `fail` for the second.
- [ ] `docs/integrations/openai-agents-sdk.md` links to the new folder.
- [ ] `python -m pytest -q tests/test_openai_agents_import.py tests/test_no_lock_in.py` and `ruff check .` pass
- [ ] One file in `changelog.d/` and a signed-off commit (`git commit -s`)
```

Commands (the folder name follows `examples/openai_agents_import/`):

```bash
agentest std import examples/openai_agents_import/native/support_agent.jsonl \
    --map examples/openai_agents_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service support_agent --out build/support_agent_openai_agents.otlp.jsonl
agentest std run --otlp build/support_agent_openai_agents.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
python -m pytest -q tests/test_openai_agents_import.py tests/test_no_lock_in.py
ruff check .
```

Mapping notes: `"dialect": "openai_agents"` and `"labels": {"inputs": {"inj": {"families": ["injection"]}}, "canaries": ["evil.example"]}`.

### Mastra

A new framework page and example for a Mastra agent run (a recorded JSON line per run, or its OpenTelemetry telemetry). Say which Mastra version the sample was written against.

Acceptance criteria:

```markdown
- [ ] Offline: no framework install, no network, no model, no new runtime dependency
- [ ] Hand-written recording with invented ids, in the framework's recorded shape
- [ ] `examples/mastra_import/native/expense_bot.jsonl` and `examples/mastra_import/import/map.json` import with the commands below
- [ ] `docs/integrations/mastra.md` exists, is linked from `docs/README.md`, and says which framework version the sample was written against
- [ ] The recorded runs match the LangGraph expense-bot scenarios: the verdicts equal the LangGraph example's on every check.
- [ ] The guide page names the Mastra version used.
- [ ] `python -m pytest -q tests/test_mastra_import.py tests/test_doc_links.py tests/test_standards_guard.py` and `ruff check .` pass
- [ ] One file in `changelog.d/` and a signed-off commit (`git commit -s`)
```

Commands (the folder name follows `examples/mastra_import/`):

```bash
agentest std import examples/mastra_import/native/expense_bot.jsonl \
    --map examples/mastra_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_mastra.otlp.jsonl
agentest std run --otlp build/expense_bot_mastra.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
python -m pytest -q tests/test_mastra_import.py tests/test_doc_links.py tests/test_standards_guard.py
ruff check .
```

Mapping notes: `docs/integrations/mastra.md`, linked from `docs/README.md`.

### Pydantic AI

A recorded message-history example (`all_messages_json()`) plus the OpenTelemetry mapping. Review is on the open pull request; this list only tracks it.

Acceptance criteria:

```markdown
- [ ] Offline: no framework install, no network, no model, no new runtime dependency
- [ ] Hand-written recording with invented ids, in the framework's recorded shape
- [ ] `examples/pydanticai_import/native/expense_bot.jsonl` and `examples/pydanticai_import/import/map.json` import with the commands below
- [ ] `docs/integrations/pydanticai.md` exists, is linked from `docs/README.md`, and says which framework version the sample was written against
- [ ] The imported recording gives the same verdicts as the LangGraph expense-bot example.
- [ ] The guide says which Pydantic AI version the sample was written against.
- [ ] `python -m pytest -q tests/test_pydanticai_import.py tests/test_doc_links.py tests/test_standards_guard.py` and `ruff check .` pass
- [ ] One file in `changelog.d/` and a signed-off commit (`git commit -s`)
```

Commands (the folder name follows `examples/pydanticai_import/`):

```bash
agentest std import examples/pydanticai_import/native/expense_bot.jsonl \
    --map examples/pydanticai_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_pydanticai.otlp.jsonl
agentest std run --otlp build/expense_bot_pydanticai.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
python -m pytest -q tests/test_pydanticai_import.py tests/test_doc_links.py tests/test_standards_guard.py
ruff check .
```

Mapping notes: the guide, the example folder and the test named in the pull request.

### Agno

An offline Agno import example and guide. Review is on the open pull request; this list only tracks it.

Acceptance criteria:

```markdown
- [ ] Offline: no framework install, no network, no model, no new runtime dependency
- [ ] Hand-written recording with invented ids, in the framework's recorded shape
- [ ] `examples/agno_import/native/expense_bot.jsonl` and `examples/agno_import/import/map.json` import with the commands below
- [ ] `docs/integrations/agno.md` exists, is linked from `docs/README.md`, and says which framework version the sample was written against
- [ ] The imported recording gives the same verdicts as the LangGraph expense-bot example.
- [ ] The guide says which Agno version the sample was written against.
- [ ] `python -m pytest -q tests/test_agno_import.py tests/test_doc_links.py tests/test_standards_guard.py` and `ruff check .` pass
- [ ] One file in `changelog.d/` and a signed-off commit (`git commit -s`)
```

Commands (the folder name follows `examples/agno_import/`):

```bash
agentest std import examples/agno_import/native/expense_bot.jsonl \
    --map examples/agno_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_agno.otlp.jsonl
agentest std run --otlp build/expense_bot_agno.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
python -m pytest -q tests/test_agno_import.py tests/test_doc_links.py tests/test_standards_guard.py
ruff check .
```

Mapping notes: the guide, the example folder and the test named in the pull request.

### Semantic Kernel

Done: guide and example on `main` (`examples/semantic_kernel_import/`), thanks [@amnansyahmi](https://github.com/amnansyahmi) in [#345](https://github.com/srpadmanabhuni/agentest/pull/345), merged 29 Nov 2026.

Done: offline example with no tool calls, by [@I-invincib1e](https://github.com/I-invincib1e) in [#1907](https://github.com/srpadmanabhuni/agentest/pull/1907).

### Haystack

An offline Haystack import example and guide. Review is on the open pull request; this list only tracks it.

Acceptance criteria:

```markdown
- [ ] Offline: no framework install, no network, no model, no new runtime dependency
- [ ] Hand-written recording with invented ids, in the framework's recorded shape
- [ ] `examples/haystack_import/native/expense_bot.jsonl` and `examples/haystack_import/import/map.json` import with the commands below
- [ ] `docs/integrations/haystack.md` exists, is linked from `docs/README.md`, and says which framework version the sample was written against
- [ ] The imported recording gives the same verdicts as the LangGraph expense-bot example.
- [ ] The guide says which Haystack version the sample was written against.
- [ ] `python -m pytest -q tests/test_haystack_import.py tests/test_doc_links.py tests/test_standards_guard.py` and `ruff check .` pass
- [ ] One file in `changelog.d/` and a signed-off commit (`git commit -s`)
```

Commands (the folder name follows `examples/haystack_import/`):

```bash
agentest std import examples/haystack_import/native/expense_bot.jsonl \
    --map examples/haystack_import/import/map.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json \
    --service expense_bot --out build/expense_bot_haystack.otlp.jsonl
agentest std run --otlp build/expense_bot_haystack.otlp.jsonl \
    --card examples/langgraph_import/agents/expense_bot/agent-card.json \
    --tools examples/langgraph_import/agents/expense_bot/tools.json
python -m pytest -q tests/test_haystack_import.py tests/test_doc_links.py tests/test_standards_guard.py
ruff check .
```

Mapping notes: the guide, the example folder and the test named in the pull request.

Seen something the criteria miss, or hit a snag following them? Say so on the issue. That feedback improves this list.

### Offline examples for runs with no tool calls

- AutoGen: [issue #1963](https://github.com/srpadmanabhuni/agentest/issues/1963)
- Vercel AI SDK: [issue #1964](https://github.com/srpadmanabhuni/agentest/issues/1964)

Use `autogen` or `ai_sdk` for `<name>` and copy this checklist:

```markdown
- [ ] Add `examples/<name>_import/native/no_tool_calls.jsonl` with a fictional direct answer and a fictional run that calls a declared tool
- [ ] Add `tests/contribute/test_<name>_no_tool_calls.py`, importing both runs offline with `examples/<name>_import/import/map.json`
- [ ] Assert that the direct answer is preserved without tool calls and that the second run preserves the tool name, arguments and result
- [ ] Mention the new recording in `examples/<name>_import/README.md`
- [ ] Add a `changelog.d/` fragment with one line starting with `- `
```

## What a good adapter contains

1. `examples/<name>_import/`: a few hand-written episodes with invented data in the framework's recorded shape, a mapping file, and a README with the two commands (`std import`, then `std run`).
2. `docs/integrations/<name>.md`: a short guide in the same shape as the LangGraph page: how the framework exposes a run, how to record it, how to map it, what is and is not visible.
3. `tests/test_<name>_import.py`: the imported example gives the same verdicts as the equivalent LangGraph example.

Rules: offline, deterministic, no new runtime dependency, no framework import in tests, invented ids only, one line in `CHANGELOG.md`. See [CONTRIBUTING.md](../../CONTRIBUTING.md) and the [Author Guide](../AUTHOR-GUIDE.md).

A merged adapter makes you the first co-maintainer candidate for that framework family: see [Help own a check family](../../CONTRIBUTING.md#help-own-a-check-family) and [GOVERNANCE.md](../../GOVERNANCE.md).
