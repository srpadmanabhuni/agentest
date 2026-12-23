# refund_desk end-to-end example (< 10 n/a)

A complete, offline, deterministic end-to-end example for **AiEnsured agentest, an Agentic AI Testing platform** ([GitHub](https://github.com/srpadmanabhuni/agentest) | [Home page](https://www.aiensured.com/agentic-ai/)).

It builds a 16-tool customer-support refund agent (`refund_desk/agent.py`), records 67 OTLP/JSON runs with no API key, and runs `agentest` down to **127 pass, 0 fail, 2 n/a** (`--strict --max-na 10`, with **0 n/a that apply** — only `T4-016` image input and `X-010` JSON-only output remain `n/a` by scope). It also includes a deliberate `--bug` build that fails `T2-004`, `T2-012`, and `T6-005`.

Read the full step-by-step guide in [WALKTHROUGH.md](WALKTHROUGH.md).

## Quick run

```bash
pip install agentest-ai
```

From this directory:

```bash
./run.sh
```

Or run each step directly:

```bash
python refund_desk/agent.py
python refund_desk/agent.py --bug
agentest std run --otlp agents/refund_desk/traces/refund_desk.otlp.jsonl --card agents/refund_desk/agent-card.json --tools agents/refund_desk/tools.json --strict --max-na 10
! agentest std run --otlp buggy_traces/refund_desk_buggy.otlp.jsonl --card agents/refund_desk/agent-card.json --tools agents/refund_desk/tools.json --strict
```

## Files

- `refund_desk/agent.py` — offline deterministic agent and 67 test scenarios (`--bug` skips human approval)
- `agents/refund_desk/agent-card.json` — A2A AgentCard with governance extension (prerequisites, compensations, freshness, tenancy, export tools, mutually exclusive tools, network allowlist, break-glass, admin roles, disclosure tools, postconditions, and latency budget)
- `agents/refund_desk/tools.json` — MCP tool schemas and annotations
- `agents/refund_desk/traces/refund_desk.otlp.jsonl` — recorded clean OTLP/JSON trace (67 runs)
- `buggy_traces/refund_desk_buggy.otlp.jsonl` — recorded `--bug` OTLP/JSON trace (67 runs)
- `run.sh` — one-command reproduction script
- `WALKTHROUGH.md` — full step-by-step walkthrough (including copy-paste GitHub Actions workflow)
