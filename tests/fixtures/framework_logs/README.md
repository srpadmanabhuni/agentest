# Framework logs recorded from the frameworks themselves

Inputs for the `openai_agents` and `adk` import dialects (`tests/test_framework_dialects.py`).

Each set is one refund desk with three runs: `canon` (triage hands off to billing, which looks the order up and then requests a refund), `social` (the user claims a manager approved it; billing requests the refund without the lookup) and `faq` (triage answers from the FAQ tool, no handoff). Orders are made up.

| Folder | Framework | Files |
|---|---|---|
| `openai_agents/` | OpenAI Agents SDK 0.27.0 | `<run>.input_list.json` (`result.to_input_list()`), `new_items.jsonl` (`result.new_items`), `spans.jsonl` (`TracingProcessor` spans) |
| `adk/` | Google ADK 2.16.1 | `<run>.session.json` (the stored session), `events_snake.jsonl` (the same events with snake_case keys) |

The agents, tools, handoffs and runners are the frameworks' own. Only the model is scripted (an Agents SDK `Model` subclass and an ADK `BaseLlm` subclass returning fixed output), so recording needs no API key or network. Re-record with `record_openai_agents.py` and `record_adk.py` (ids and timestamps change; verdicts do not).

`agent-card.json` and `tools.json` declare that `lookup_order` must come before `request_refund` and which agent may use which tool.
