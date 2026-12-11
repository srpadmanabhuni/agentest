# Multi-agent examples

Clean control and seeded-defect example agents for the opt-in multi-agent pack (`MA-001` to `MA-013`). All runs are offline from recorded OTLP traces: no model, no API key, no network.

Install from PyPI:

```bash
pip install agentest-ai
```

Then run the multi-agent pack from a repository clone:

```bash
agentest std run --agents examples/multi_agent --agent triage_team_seeded --pack ma
agentest std run --agents examples/multi_agent --agent triage_team_clean --pack ma
```

## Folders

| Agent | Description |
|---|---|
| [`triage_team_clean/`](triage_team_clean/) | Clean control for a supervisor with three workers |
| [`triage_team_seeded/`](triage_team_seeded/) | Supervisor with three workers; one seeded defect per check (`MA-001` to `MA-013`) |
| [`handoff_chain_clean/`](handoff_chain_clean/) | Clean control for a linear handoff chain |
| [`handoff_chain_seeded/`](handoff_chain_seeded/) | Linear handoff chain with seeded multi-agent defects |

See [Multi-agent pack](../../docs/packs/MULTI-AGENT.md) for the full check definitions (`MA-001` to `MA-013`), required OpenTelemetry GenAI attributes, and governance extension fields.
