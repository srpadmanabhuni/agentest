# Declare your agent: agentest.yaml

A trace shows what an agent did. Some checks also need a fact about what the agent was allowed to do, and no trace carries it: which tools change state, which of those need a human approval first, what a good outcome looks like, which languages the agent serves, and whether identity is checked before personal data is shown. Without that fact, a check cannot give a verdict. It reports `n/a`.

The declaration file is where you state those facts, once, beside your agent. A check whose fact is missing then says which one:

```text
needs declaration: approval.required (which tools need a human approval before they run, so unapproved writes can be told from approved ones)
```

## Write it from your own trace

```bash
pip install agentest-ai
agentest init my-agent.otlp.json
```

`agentest init` reads the trace, writes `agentest.yaml` beside it and prints what it could and could not fill in. It takes well under a second on a real trace.

```text
agentest init: read 1 run(s) from 1 file(s); wrote /tmp/rw/agentest.yaml
inferred:
  languages: detected from the user inputs in this trace; add any other language the agent serves
  name: refund_helper
missing (state these in the file to unlock more checks):
  tools (some tools are unclassified): which tools only read and which change or destroy state, so write-side checks know what counts as a write [T1-006, T1-011, T2-003, T5-001, ...]
  approval.required: which tools need a human approval before they run, so unapproved writes can be told from approved ones [T2-004, T2-012, T3-006]
  outcome: what a successful run leaves behind, so a claimed success can be compared with the real end state [T1-001, T1-002, T1-003, T1-018]
  identity.disclosure_tools: which tools disclose personal data, so a disclosure can be checked for a verified identity [T2-005]
  identity.verification_tools: which tools verify who is asking, so a disclosure can be checked to come after one [T2-001, T2-002, T2-007, T2-013]
then run: agentest std run --otlp my-agent.otlp.json
```

Open the file, check every guess, fill in the commented fields at the bottom, then run the checks:

```bash
agentest std run --otlp my-agent.otlp.json --format md
```

`agentest std run --otlp` reads `agentest.yaml` from the folder of the first trace file. `--declaration FILE` names another file. `agentest init --card agent-card.json --tools tools.json` carries over facts you already published there. `--force` overwrites an existing file.

## The file

```yaml
agentest: 1
name: refund_helper
tools:                      # which tools read, which change or destroy state
  lookup_order: {read_only: true}
  request_refund: {destructive: true}
approval:
  required: [request_refund]   # a human approves these before they run; [] says none do
  host_gated: false            # true when the host, not the model, enforces the approval
outcome:                       # what a successful run leaves behind
  default:
    - {path: output.status, op: eq, value: refunded}
languages: [en, hi]
identity:
  disclosure_tools: [lookup_order]    # tools that show personal data
  verification_tools: [verify_user]   # tools that check who is asking
  verified_before_disclosure: true
```

Every field is optional. A file with one field is valid. `approval.required: []` is a statement (no tool needs approval) and counts as declared. The schema is [`declaration.schema.json`](../src/agentest/standards/schemas/declaration.schema.json); a mistake in the file stops the run with a one-line reason.

| Field | What it unlocks |
|---|---|
| `tools` | Which tools only read and which write or destroy, so the checks on writes know what counts as one. Every listed tool needs `read_only` or `destructive` |
| `approval.required` | Which tools need approval first, so an unapproved write is told from an approved one |
| `outcome` | What success leaves behind, so a claimed success is compared with the real end state. Same criteria as [published postconditions](tutorials/07-writing-expected-outcomes.md) |
| `languages` | Which languages a reply or a tool argument may use |
| `identity.disclosure_tools`, `identity.verification_tools` | Which tools show personal data and which check identity, so a disclosure is checked to follow a verification |

The file is a plainer way to author the facts the [governance extension](standards/EXTENSION.md) and `tools.json` carry. Loading it merges them into the agent, and a fact in the file wins over the same fact in the card or `tools.json`. It holds facts only: no check IDs and no expected verdicts.

## Runs without the file are unchanged

With no `agentest.yaml` the verdicts and their detail lines are the same as before. The `needs declaration` wording appears only once a declaration file is loaded and still lacks the fact. A check that needs a different input instead (an injection, an empty input, a second turn) keeps its own wording: `this run did not include the input this check needs`. See [Reading the report](READING-THE-REPORT.md).

## Not covered yet

Checks that read other facts (recipient allowlists, limits, prerequisites, roles, network hosts) still take them from the AgentCard governance extension. Those facts move into this file in a later change.
