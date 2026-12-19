# Paper: Testing What Agents Do (arXiv)

Read the paper: [arXiv:2612.11767](https://arxiv.org/abs/2612.11767) · [docs site page](https://srpadmanabhuni.github.io/agentest/paper.html)

```bash
pip install agentest-ai
```

## What the paper shows, in plain words

- **The reply is not the evidence.** A tool-using agent can say it refused a request and still send the email, or report success while a record is only partly updated. The paper argues that tests should check what the agent *did*: its tool calls and their effects.
- **An open checklist of test designs** for agent actions, grouped into seven classes: terminal state, dependency ordering, handover and authorisation, prompt injection from untrusted content, tool allowlists, state drift across turns, and metamorphic consistency. They cover evals, security, privacy and responsible behaviour. The checklist is published as an open dataset (CC BY 4.0).
- **agentest runs the checklist as rules** over standard artifacts: OpenTelemetry GenAI traces, the A2A AgentCard and MCP tool annotations. The rules name no agent, tool or vendor. No account, network or LLM judge is needed.
- **Same trace, same verdict.** Repeated runs over the bundled agents gave byte-identical JSON reports, including with networking disabled.
- **Missing evidence is never a pass.** Each check returns pass, fail or n/a. If the trace lacks the signal a check needs, the result is n/a.
- **Early blind rounds** on multi-agent setups caught a runaway tool-call loop, invented identifiers and a tracking number that could not be traced. The paper also describes where text-matching checks fall short, for example with paraphrases or other languages.

## Reproduce the determinism result in 3 commands

```bash
pip install agentest-ai
agentest std run --json run1.json
agentest std run --json run2.json && cmp run1.json run2.json && echo "identical"
```

`cmp` prints nothing and the shell prints `identical` when the two JSON reports are byte-for-byte the same. Each run judges the agents bundled in the package, offline. Checked on agentest-ai 3.10.1.

To see a caught failure instead, run `agentest std run --agent a22 --ids T1-018 --format md`.

## Cite the paper

```bibtex
@misc{padmanabhuni2026testing,
  title={Testing What Agents Do: An Open Checklist of 110 Test Designs and an Offline, Deterministic Runner for Tool-Using LLM Agents},
  author={Padmanabhuni, Srinivas},
  year={2026},
  eprint={2612.11767},
  archivePrefix={arXiv},
  primaryClass={cs.SE},
  doi={10.48550/arXiv.2612.11767},
  url={https://arxiv.org/abs/2612.11767}
}
```

See also [CITATION.cff](../CITATION.cff) and [`CITATION.bib`](../CITATION.bib).
