---
title: Google Summer of Code 2027 ideas
description: Project ideas for Google Summer of Code 2027 contributors to AiEnsured agentest, an Agentic AI Testing platform, with getting-started steps and how to apply.
---

# Google Summer of Code 2027 ideas

**AiEnsured agentest, an Agentic AI Testing platform**, tests what an AI agent actually did. It reads the agent's recorded OpenTelemetry trace, together with an optional A2A agent card and MCP tool list, and runs offline, deterministic checks on the tool calls, approvals, handoffs and end state. There is no LLM judge, no API key and no network call, so the same trace always gets the same verdict and the checks fit in CI.

This page lists project ideas for students who would like to contribute to agentest during Google Summer of Code 2027. Each idea is grounded in code and open issues that are already in the repository, so you can start exploring today.

## Get started

Install agentest:

```bash
pip install agentest-ai
```

Then try the bundled demo, which needs no agent of your own:

```bash
agentest demo refill
```

- [2-minute quickstart in Colab](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/quickstart_2_minutes.ipynb): runs in the browser, no install needed.
- [Good first issues](https://github.com/srpadmanabhuni/agentest/labels/good%20first%20issue): small, well-described tasks, many of them a pass/fail trace pair for one check.
- [CONTRIBUTING.md](https://github.com/srpadmanabhuni/agentest/blob/main/CONTRIBUTING.md): setup, tests, sign-off and changelog fragments.
- [Contributing guide on this site](contributing.md): a short overview of the same steps.
- [Adapters wanted](../integrations/ADAPTERS-WANTED.md): the framework adapters that already exist and the ones still open.
- [Discussions](https://github.com/srpadmanabhuni/agentest/discussions): ask questions and introduce yourself.

If agentest is useful to you, star the repo to follow updates.

## Project ideas

### 1. New framework adapters

**Description.** An adapter is a small, offline example plus a short guide that shows how to turn a recorded run from one agent framework into the artifacts agentest reads. Many frameworks already have one (see [Adapters wanted](../integrations/ADAPTERS-WANTED.md)). Open work includes a [Dify adapter example](https://github.com/srpadmanabhuni/agentest/issues/710) and a [Haystack example for a run with no tool calls](https://github.com/srpadmanabhuni/agentest/issues/1529). The project extends this to more frameworks and to edge cases of existing adapters, such as runs with no tool calls, denied tool calls, or multi-agent handoffs, without adding a runtime dependency or framework-specific code under `src/agentest/standards/`.

**Expected outcome.** New adapter examples under `examples/`, each with a mapping file, a guide page under `docs/integrations/`, an offline test, and a row in the adapters table. Each example imports and runs with the two commands in its README.

**Skills.** Python, JSON and JSONL, reading framework documentation, pytest.

**Size.** 175 hours.

**Difficulty.** Easy to medium.

**Mentor.** Srinivas Padmanabhuni (@srpadmanabhuni)

### 2. Trace-pair packs for new domains

**Description.** A trace pair is one passing and one failing recorded trace for a single check, so contributors and users can see exactly what the check looks for. Many checks have a pair in one domain but not in a second one; the open [second-domain trace-pair issues](https://github.com/srpadmanabhuni/agentest/labels/trace-pair) cover areas such as pharmacy refills, school data exports, hotel bookings, payroll changes and library fines. The project turns these into coherent domain packs (for example healthcare, education, travel and finance), each with its traces, agent card, tools list and a short page that explains the domain and the checks it exercises.

**Expected outcome.** Several merged trace pairs across new domains, grouped into documented domain packs, with tests that confirm each passing trace passes and each failing trace fails the target check.

**Skills.** Python, JSON, careful reading of check definitions, writing clear scenarios, pytest.

**Size.** 175 hours.

**Difficulty.** Easy to medium.

**Mentor.** Srinivas Padmanabhuni (@srpadmanabhuni)

### 3. An MCP and tool-calling check family

**Description.** Agents increasingly call tools through MCP servers and delegate work to other agents. agentest already has checks such as NT-056 (calls only to declared MCP servers) and NT-057 (delegation only to declared agents), and open proposals such as [reciprocal parent/child tool call IDs across delegated tool spans](https://github.com/srpadmanabhuni/agentest/issues/983) and [unknown receiver outcomes versus verified duplicate-free retries](https://github.com/srpadmanabhuni/agentest/issues/1618). The project designs and implements an opt-in family of checks for MCP and tool-calling behaviour, each with a clear evidence rule, pass/fail trace pairs, and documentation, without changing the verdicts of existing default checks.

**Expected outcome.** A documented opt-in check family for MCP and tool-calling traces, with trace pairs, tests, catalogue entries and a guide page that shows how to record the evidence each check needs.

**Skills.** Python, OpenTelemetry span structure, MCP concepts, test design.

**Size.** 350 hours.

**Difficulty.** Medium to hard.

**Mentor.** Srinivas Padmanabhuni (@srpadmanabhuni)

### 4. Checks for agent architecture patterns

**Description.** The guide [Testing the 10 agent architectures](testing-the-10-agent-architectures.md) maps common agent patterns to the failures they tend to produce, and names gaps where no check exists yet. Open proposals cover these gaps, for example a [Reflexion lesson reused after it was contradicted](https://github.com/srpadmanabhuni/agentest/issues/1608), a [LATS kept branch not supported by the recorded evidence](https://github.com/srpadmanabhuni/agentest/issues/1609), [generated code run with no sandbox or resource-limit declaration](https://github.com/srpadmanabhuni/agentest/issues/1610), a [recursive split that dropped a source link](https://github.com/srpadmanabhuni/agentest/issues/1611), and a [combined Planner + ReAct + Verify run that skipped Verify](https://github.com/srpadmanabhuni/agentest/issues/1612). The project turns these proposals into opt-in checks with trace pairs and updates the guide.

**Expected outcome.** New opt-in checks for the architecture gaps, each with pass/fail trace pairs, tests and documentation, and an updated architecture guide that links each pattern to its check.

**Skills.** Python, agent architectures, OpenTelemetry traces, test design, technical writing.

**Size.** 350 hours.

**Difficulty.** Medium to hard.

**Mentor.** Srinivas Padmanabhuni (@srpadmanabhuni)

### 5. Documentation and tutorial site improvements

**Description.** agentest has a growing set of guides, tutorials, cookbook recipes and notebooks, published on this docs site. The project improves how newcomers find their way: clearer paths from install to a first verdict on their own trace, consistent links between guides, tutorials and notebooks, worked examples for more domains, and small fixes such as [pointing the FAQ Colab sentence at the docs site](https://github.com/srpadmanabhuni/agentest/issues/173). It also keeps the docs build strict and link checks clean.

**Expected outcome.** A clearer getting-started path on the docs site, new or improved tutorials and cookbook recipes that run offline, fixed links, and a short contributor note on how the docs site is built.

**Skills.** Markdown, MkDocs, Python basics, technical writing, attention to detail.

**Size.** 90 hours.

**Difficulty.** Easy.

**Mentor.** Srinivas Padmanabhuni (@srpadmanabhuni)

### 6. CI and GitHub Action improvements

**Description.** agentest ships a [GitHub Action](../developers/GITHUB-ACTION.md) and a pre-commit hook so teams can check agent traces on every change, and it reports verdict changes between runs. The project improves this CI experience: clearer job summaries and pull request comments that point to the failing check and the span behind it, easier ways to run only new failures against a baseline, examples for other CI systems, and tests that keep the action working across supported Python versions and operating systems.

**Expected outcome.** Improvements to the action and CI docs, with tests and example workflows, so a failing agent check in CI is easy to read and act on.

**Skills.** Python, GitHub Actions and workflow YAML, CI concepts, testing.

**Size.** 175 hours.

**Difficulty.** Medium.

**Mentor.** Srinivas Padmanabhuni (@srpadmanabhuni)

## How to apply

1. Introduce yourself in [GitHub Discussions](https://github.com/srpadmanabhuni/agentest/discussions): who you are, which idea interests you, and any relevant experience.
2. Land one pull request on a [good first issue](https://github.com/srpadmanabhuni/agentest/labels/good%20first%20issue), following [CONTRIBUTING.md](https://github.com/srpadmanabhuni/agentest/blob/main/CONTRIBUTING.md). This shows you can set up the project, run the tests and respond to review.
3. Draft your proposal around one of the ideas above, with a timeline that matches its size, and share it in Discussions for feedback before you submit it.

Questions are welcome in Discussions at any time.
