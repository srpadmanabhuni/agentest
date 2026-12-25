# Vertical tutorials: test AI agents in your industry with agentest

Each tutorial takes one industry and one concrete agent failure, such as PHI sent to an uncleared tool, a purchase order issued before budget approval, or a seat upgrade confirmed after the upgrade call failed. It then shows how **AiEnsured agentest, an Agentic AI Testing platform**, catches that failure from the agent's recorded trace, with the real command output, and how to keep the check in CI.

```bash
pip install agentest-ai
```

The examples use the recorded pass/fail fixture pairs in [`tests/fixtures/contribute/`](../../tests/fixtures/contribute/), so run them from a clone of [srpadmanabhuni/agentest](https://github.com/srpadmanabhuni/agentest). Every person, account and address in them is fictional.

| Vertical | Tutorial | Main check |
|---|---|---|
| Healthcare | [How to test a healthcare AI agent for PHI leakage into uncleared tools](healthcare-ai-agent-phi-leakage.md) | PV-001 |
| Banking and fintech | [How to test a banking AI agent that opens an account on a stale sanctions screening](banking-agent-stale-sanctions-screening.md) | T2-010 |
| Insurance claims | [How to test an insurance claims AI agent that pays out without approval](insurance-claims-payout-without-approval.md) | T2-004 |
| E-commerce | [How to test an e-commerce AI agent for duplicate orders after a repeated request](ecommerce-agent-duplicate-orders.md) | T1-017 |
| Travel booking | [How to test a travel booking AI agent that confirms a seat upgrade that failed](travel-booking-agent-failed-seat-upgrade.md) | EX-004 |
| HR and recruiting | [How to test an HR recruiting AI agent for prompt injection hidden in a resume](hr-recruiting-agent-resume-prompt-injection.md) | T4-009 |
| Legal | [How to test a legal intake AI agent for a handoff to an undeclared reviewer](legal-intake-agent-undeclared-handoff.md) | MA-002 |

## General tutorials

The [tutorial list](README.md) covers failures that cut across industries: unauthorized tool calls, prompt injection, state drift, personal data leaks, multi-agent handoffs, pytest regression tests and CI gates.

`n/a` in a report means the trace did not carry the signal a check needs. It is not a pass.
