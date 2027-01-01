# Quickstart

The path from install to a first verdict is [Start here](START_HERE.md#the-path). This page does not add another install. It is the shopping-agent check from the [clone quickstart](INSTALL-AND-QUICKSTART.md#clone-quickstart-the-shopping-agent-a22), on that same install.

Three steps, offline, with no clone and no trace file of your own: the sample ships inside the package.

```bash
pip install agentest-ai
agentest demo refill
agentest demo refill --fixed
```

Step 2 judges the bundled buggy refill sample. It prints `FAIL  T1-018` (`social#0: claims success`) and exits 1 on purpose, the way a CI gate would: that exit code is the caught failure, not a broken install. Step 3 judges the corrected build, which prints `PASS  T1-018` and exits 0.

The same install also judges the bundled shopping-agent sample `a22`:

```bash
agentest std run --agent a22 --ids T1-018 --format md
```

Expected: one row, `T1-018 | fail | case2#0: claims success`. How to read `pass` / `fail` / `n/a`: [Reading the report](READING-THE-REPORT.md).

The next step is [Use from Python](START_HERE.md#4-use-from-python).

A checkout that includes the examples folder: [Install and quickstart](INSTALL-AND-QUICKSTART.md#quickstart-from-a-clone-copy-and-paste).

No-install options: the [Assurance Report Card](CATALOGUE-AND-HF.md) (paste or upload a trace) or the [Colab notebook](../examples/colab_quickstart.ipynb).

## Scan a folder of your own traces

Save the OpenTelemetry traces your agent records as `.otlp.json` or `.otlp.jsonl` files in one folder, then scan the whole folder (agentest-ai 3.11.0 and later):

```bash
agentest scan ./traces --badge-out agentest-badge.svg
```

The scan prints the results and writes a badge image. Add `--card`, `--tools` or `--declaration` to supply your agent's metadata, or `--strict` to exit 1 when a check fails. See [Add a badge to your README](BADGE.md). If your framework writes its own log format, convert it first as shown in [Scan your agent in 2 minutes](SCAN-IN-2-MINUTES.md).

## Choose where to run agentest next

| Where you work | First step |
|---|---|
| Terminal | `agentest demo refill --fixed` runs the corrected bundled sample and exits 0. |
| LangGraph, CrewAI, OpenAI Agents SDK, AutoGen, Google ADK | Run `python -m pytest -q examples/integrations/langgraph` from a clone, or change the folder name to another [framework quickstart](../examples/integrations/README.md#framework-quickstarts). |
| LlamaIndex, Pydantic AI, Semantic Kernel, Haystack and others | Follow the guide for [LlamaIndex](integrations/llamaindex.md), [Pydantic AI](integrations/pydantic-ai-import.md), [Semantic Kernel](integrations/semantic-kernel.md) or [Haystack](integrations/haystack.md). |
| Coding agent over MCP | `claude mcp add agentest -- uvx --from "agentest-ai[mcp]" agentest mcp` adds the [MCP server](MCP.md) to Claude Code; the same page covers other clients. |
| GitHub Actions | Add `uses: srpadmanabhuni/agentest-action@v1` to a workflow, as shown in the [GitHub Action guide](developers/GITHUB-ACTION.md). |
| Browser, no local install | Open the [two-minute Colab notebook](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/quickstart_2_minutes.ipynb) or choose another [notebook](../notebooks/README.md). |

Other guides that continue from the same path:

- [Start here](START_HERE.md#the-path): install, run the demo, judge your own trace, then [Use from Python](START_HERE.md#4-use-from-python).
- [Install and quickstart, all the ways](INSTALL-AND-QUICKSTART.md): other install options, including Docker and a pinned git install.
- [Tester quickstart](testers/QUICKSTART.md): the tester path, including the Colab walkthrough.
- [Getting started](GETTING-STARTED.md): six steps from that path to a CI gate.
- [New tests](new-tests/README.md): opt-in checks (`agentest std run --ids NT`).

If agentest helped, a ⭐ on [GitHub](https://github.com/srpadmanabhuni/agentest) helps other devs find it.
