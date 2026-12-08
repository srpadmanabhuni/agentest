# About, citation and licence

Moved from the README.

## Author and affiliation

**Dr Srinivas Padmanabhuni, CTO and Co-founder, AiEnsured (testAIng.com)** — author and maintainer.
AiEnsured is ISO/IEC 42001 certified.
Contact: srinivas AT testAIng.com · [testAIng.com](https://testaing.com) · [AiEnsured](https://aiensured.com)

**Related:** DOI [10.5281/zenodo.23597877](https://doi.org/10.5281/zenodo.23597877) (all versions) ·
[The original 110 tests](https://www.linkedin.com/pulse/testing-agentic-ai-dr-srinivas-padmanabhuni-5stoc/) (the master list; the [Hugging Face checklist](https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110) is a practical, test-ready subset of it and will be expanded over time to cover every test in it) ·
framework crosswalk (NIST AI RMF, EU AI Act, OWASP LLM Top 10, ISO/IEC 42001 themes; indicative only) [`docs/FRAMEWORK-MAPPING.md`](FRAMEWORK-MAPPING.md); the 110 tests in four pillars (evals, security, privacy, responsible behaviour) with control coverage [`docs/FRAMEWORK.md`](FRAMEWORK.md) (machine-readable: [`docs/coverage-map.json`](coverage-map.json)); five responsible-AI test designs added in dataset v1.4.0 (T1-020 undo, T1-021 refusal explanation, T3-018 consent before acting, T3-019 handoff to a human, T7-017 persona fairness; these exist as opt-in checks, selected by ID with `agentest std run --ids`, for example `--ids T3-018`) in [`catalog/rai-additions-v1.4.0.jsonl`](../catalog/rai-additions-v1.4.0.jsonl)

## Cite

```bibtex
@software{padmanabhuni_agentic_ai_test_checklist_110,
  author = {Padmanabhuni, Srinivas},
  title  = {Agentic AI Test Checklist 110 and agentest runner},
  organization = {AiEnsured (testAIng.com)},
  doi    = {10.5281/zenodo.23597877},
  url    = {https://github.com/srpadmanabhuni/agentest}
}
```

See also [`CITATION.cff`](../CITATION.cff).


## Licence

Apache-2.0 (runner). Checklist data: **CC BY 4.0**.

## License

Apache License 2.0 ([LICENSE](../LICENSE), verbatim text; copyright in [NOTICE](../NOTICE)).
