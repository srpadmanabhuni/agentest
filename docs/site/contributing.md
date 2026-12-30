# Contributing

Thanks for helping with AiEnsured agentest, an Agentic AI Testing platform.

- Pick an open issue labelled [good first issue](https://github.com/srpadmanabhuni/agentest/labels/good%20first%20issue). A typical first one adds a pass/fail trace pair for one check.
- Read [CONTRIBUTING.md](https://github.com/srpadmanabhuni/agentest/blob/main/CONTRIBUTING.md) for setup, tests and changelog fragments.
- Ask questions in the [agentest Discord](https://discord.gg/7mnsWRGt5N), #help and #contributors channels.

## Setup

```bash
git clone https://github.com/srpadmanabhuni/agentest.git
cd agentest
pip install -e ".[dev]"
python -m pytest -q
ruff check .
```

## Changelog fragments

Add one bullet in a new file under `changelog.d/`, starting with `- **Area:**`. See [changelog.d/README.md](https://github.com/srpadmanabhuni/agentest/blob/main/changelog.d/README.md).

## Cookbook and notebooks

Recipes live in [docs/cookbook](https://github.com/srpadmanabhuni/agentest/tree/main/docs/cookbook) and notebooks in [notebooks](https://github.com/srpadmanabhuni/agentest/tree/main/notebooks). A new recipe gives the problem, a snippet that runs offline and the output it prints.

## Google Summer of Code 2027

See [Google Summer of Code 2027 ideas](gsoc-2027-ideas.md) for project ideas and how to apply.
