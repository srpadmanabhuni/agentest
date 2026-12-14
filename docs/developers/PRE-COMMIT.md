# Check recorded traces with pre-commit

Use a repository-local hook to check staged OpenTelemetry traces before a commit. The first hook run installs `agentest-ai` into its Python environment. The checks then run offline on the recorded traces. [Repository-local hooks](https://pre-commit.com/#repository-local-hooks)

## Configure the hook

Save this hook in `.pre-commit-config.yaml` at the repository root.

```yaml
repos:
  - repo: local
    hooks:
      - id: agentest-traces
        name: Audit recorded agent traces
        language: python
        additional_dependencies: [agentest-ai]
        entry: agentest std run --strict --otlp
        files: '\.otlp\.jsonl?$'
```

The file filter selects `.otlp.json` and `.otlp.jsonl` traces. Pre-commit appends the selected paths to `entry`, so keep `--otlp` last. `--strict` makes a failed Agentest verdict fail the hook.

Install pre-commit and enable the hook. [pre-commit installation](https://pre-commit.com/#install)

```bash
pre-commit install
pre-commit run --all-files
```

`pre-commit run --all-files` checks all tracked files that match the filter. A regular commit checks the staged files that match it.

## Supply agent metadata

For an MCP tools list, put `--tools traces/tools.json` before `--otlp` in `entry`.

```yaml
entry: agentest std run --strict --tools traces/tools.json --otlp
```

To create a declaration, run the installed Agentest CLI on one of your traces. [Start here](../START_HERE.md#the-path)

```bash
agentest init traces/run.otlp.json
```

Review the generated `traces/agentest.yaml` and fill in the facts about your agent. For this file, use `--declaration traces/agentest.yaml` before `--otlp` in `entry`. Tool annotations and declaration fields let Agentest evaluate checks that would otherwise report `n/a` for missing metadata. [Declaration reference](../DECLARATION.md)
