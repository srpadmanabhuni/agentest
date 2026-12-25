# Check multi-agent handoffs

**Problem.** In an intake, billing and shipping chain, billing refunds a different order and amount than it was handed, shipping fails while the final answer says everything succeeded, or two agents bounce the case back and forth. Each agent looks fine on its own; the defect is in the handoff.

## Run it

From a clone of [the repository](https://github.com/srpadmanabhuni/agentest), judge the recorded handoff chain that carries these defects. The multi-agent checks are the opt-in `ma` pack:

```bash
git clone --depth 1 https://github.com/srpadmanabhuni/agentest.git
cd agentest
pip install agentest-ai
agentest std run --agents examples/multi_agent --agent handoff_chain_seeded --pack ma --format md
agentest std run --agents examples/multi_agent --agent handoff_chain_clean --pack ma --format md
```

## Expected output

Seeded chain (fail rows):

```text
4 pass, 4 fail, 5 n/a over 1 agent(s).
| MA-002 | fail | seed_chain_loop: billing -> intake is not a declared delegation; seed_chain_loop: billing -> intake is not a declared delegation; seed_chain_loop: billing -> intake is not a declared delegation; seed_ |
| MA-004 | fail | seed_chain_loop: billing <-> intake ping-pong (3x/3x) |
| MA-006 | fail | seed_chain_context: billing wrote ORD-1003 not in its handoff; seed_chain_context: billing wrote amount=250.0 not in its handoff |
| MA-009 | fail | seed_chain_failure: shipping failed but the answer claims success |
```

Clean chain:

```text
7 pass, 0 fail, 6 n/a over 1 agent(s).
```

The declared delegation edges and limits come from the `multiAgent` block of the agent card, so record your own chain with an AgentCard that declares them. Walkthrough: [Tutorial 5: multi-agent handoffs](../tutorials/05-multi-agent-handoffs.md).
