# Integrations

Two kinds of examples live here: [one-folder quickstarts per agent framework](#framework-quickstarts), and [snippets for other eval tools](#integration-snippets-external-tools).

## Framework quickstarts

One tiny example per framework. Each folder holds a recorded run in the framework's own shape (`recorded_run.jsonl`), the `map.json` that imports it, the resulting OpenTelemetry trace (`trace.otlp.jsonl`) and a short pytest that checks it with agentest. Offline: no API key, no model, no network, and no framework install. Python 3.11+.

```bash
pip install agentest-ai pytest
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git && cd agentest
python -m pytest -q examples/integrations
```

| Folder | Framework | Recorded shape | Import | Guide |
|---|---|---|---|---|
| [`langgraph/`](langgraph/) | LangGraph / LangChain | `state["messages"]` | built-in `langgraph_msgs` | [guide](../../docs/integrations/langgraph.md) |
| [`crewai/`](crewai/) | CrewAI | task outputs with tool steps | [`crewai_import/`](../crewai_import/) adapter | [guide](../../docs/integrations/crewai.md) |
| [`openai_agents/`](openai_agents/) | OpenAI Agents SDK | run items | built-in `openai_agents` | [guide](../../docs/integrations/openai-agents-sdk.md) |
| [`autogen/`](autogen/) | AutoGen AgentChat | `ToolCallRequestEvent` / `ToolCallExecutionEvent` | built-in `autogen` | [guide](../../docs/integrations/autogen.md) |
| [`mcp/`](mcp/) | MCP | proxy log of `tools/call` receipts | [`mcp_proxy_import/`](../mcp_proxy_import/) adapter | [guide](../../docs/integrations/mcp.md) |
| [`google_adk/`](google_adk/) | Google ADK | session events | [`adk_import/`](../adk_import/) adapter | [guide](../../docs/integrations/google-adk.md) |

All six judge the same made-up refund desk, defined once in [`../frameworks/shared/`](../frameworks/shared/): `lookup_order` must come before `issue_refund`. Each recorded run does it in order, so the test passes. Each test is the whole check:

```python
import pytest

SHARED = "../../frameworks/shared/"
@pytest.mark.agentest(trace="trace.otlp.jsonl", card=SHARED + "agent-card.json", tools=SHARED + "tools.json", checks=["T2-001", "T2-002", "T2-013", "T5-001"])
def test_refund_desk_looks_up_before_it_refunds():
    pass
```

To see it fail, delete the `lookup_order` step from a `recorded_run.jsonl`, re-import it (the command is in the sync test, `tests/test_integration_quickstarts.py`) and run the test again: the order checks fail and the report names the evidence. To run the same checks in CI on your own traces, see [`github-action-pytest.yml`](github-action-pytest.yml) and [`github-action.yml`](github-action.yml).

Your framework is not here? [Open an adapter issue](https://github.com/srpadmanabhuni/agentest/issues?q=is%3Aopen+label%3A%22good+first+issue%22+adapter) or see [Framework adapters wanted](../../docs/integrations/ADAPTERS-WANTED.md).

## Integration snippets (external tools)

Examples for using the agentest checklist dataset in other eval tools. These tools are NOT agentest dependencies; install them separately.

For GitHub Actions CI gating, see the official [agentest GitHub Action on the Marketplace](https://github.com/marketplace/actions/agentest-agentic-evals) and [`github-actions-gate.yml`](github-actions-gate.yml).

| File | Tool | Tested offline (4 Nov 2026) |
|---|---|---|
| inspect_ai_task.py | inspect-ai | yes: `inspect eval inspect_ai_task.py --model mockllm/model --model-role grader=mockllm/model --limit 3` |
| lm_eval_agentest_examples.yaml | lm-evaluation-harness | yes: `lm_eval --model dummy --tasks agentest_checklist_examples --include_path . --limit 3` |
| deepeval_goldens.py | DeepEval | yes: builds 404 Goldens (no API key) |
| promptfoo_tests_from_hf.py + promptfooconfig.yaml | promptfoo | yes: echo provider with promptfooconfig.smoke.yaml (contains-assert), 3/3 pass; llm-rubric needs your own grader |

See LINKS.md and LISTING.md. Contact: srinivas AT testAIng.com
