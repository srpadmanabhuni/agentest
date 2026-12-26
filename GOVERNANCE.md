# Governance

**AiEnsured agentest, an Agentic AI Testing platform** is maintained by Dr Srinivas Padmanabhuni. This page says how decisions are made and how a contributor becomes a co-maintainer. It is short on purpose.

## Roles

| Role | How you get it | What you can do |
|---|---|---|
| Contributor | open an issue, a discussion comment, a label file or a pull request | propose changes; everything goes through a pull request |
| Co-maintainer | **three merged pull requests** (any mix of code, tests, docs, adapters or [labelling](docs/contributing/LABELLING.md) batches), then an invitation | triage issues and answer questions for one family; review pull requests in that area with a maintainer; keep the family's docs and sample traces current; be named in the README for that family. Repository permissions beyond triage are granted case by case by the maintainer |
| Maintainer | the repository owner | merges, releases, final say |

Co-maintainers and contributors can read the published test designs straight from Hugging Face when they review a family (optional; the repo bundles the same rows): `load_dataset("srinivaspadmanabhuni/agentic-ai-test-checklist-110", "all", split="train")`. See [CONTRIBUTING.md](CONTRIBUTING.md#help-own-a-check-family).

There is no obligation attached to being a co-maintainer, and no money. You can step down at any time by saying so in the contributor discussion.

## The path to co-maintainer

1. Get three pull requests merged. Small ones count: a fixture pair, a docs fix, a good first issue.
2. Say which family you would like to look after (a check family, a framework adapter family, docs, or labelling) in the [co-maintainer discussion](https://github.com/srpadmanabhuni/agentest/discussions/102) or the [contributor week thread](https://github.com/srpadmanabhuni/agentest/discussions/100).
3. A maintainer replies with an invitation, or with what to do next. The README then names you for that family.

## What stays with the maintainer

- Changes to how checks score or what a verdict means. A pull request may propose them; a maintainer decides. A pull request that moves verdicts on the bundled example agents must say so (the CI verdict-diff comment shows it).
- Releases and what goes to package registries.
- Who may merge.
- Labels used for any published measurement: labels are locked before predictions run ([labelling](docs/contributing/LABELLING.md)).

## Everyone

Follow the [Code of Conduct](CODE_OF_CONDUCT.md). Sign off your commits ([DCO](CONTRIBUTING.md#sign-your-commits-dco)). Disagree in the open, about the change, not the person.

## Community deputies

Community deputies are contributors who help run the community: they welcome newcomers, give first reviews, keep starter issues ready, and help more developers try agentest. The role is voluntary, carries no obligation and no money, and can be ended at any time by saying so. Deputies do not merge; merges, releases and final decisions stay with the maintainer.

| Deputy | Focus |
|---|---|
| [@AdithyaKotian](https://github.com/AdithyaKotian) | newcomer onboarding and first reviews on good-first-issue pull requests |
| [@tondad80-dev](https://github.com/tondad80-dev) | multi-agent examples, and bringing framework developers in |
| [@santhoshelumalai701-create](https://github.com/santhoshelumalai701-create) | keeping the good-first-issue pool stocked, and welcome replies |
| [@Amaann190](https://github.com/Amaann190) | developer communities and colleges, and short try-it tutorials |
| [@JayChauhan2](https://github.com/JayChauhan2) | privacy trace pairs, and helping new contributors in that area |

The role was offered to these five contributors on 26 Dec 2026. A deputy is listed as active once they reply to accept on their offer thread.

### How deputies help

- **First review.** A deputy may leave a first review on a newcomer's pull request in their area: does it add a passing and a failing trace, is the trace redacted, does CI pass. A maintainer still merges.
- **Triage.** Once a deputy has accepted a collaborator invitation, [CODEOWNERS](.github/CODEOWNERS) can request their review on pull requests in their area.
- **Starter issues.** Deputies help keep [good first issues](https://github.com/srpadmanabhuni/agentest/issues?q=is%3Aopen+label%3A%22good+first+issue%22) open, well scoped and labelled.

### Where to get help

- New here? Pick a [good first issue](https://github.com/srpadmanabhuni/agentest/issues?q=is%3Aopen+label%3A%22good+first+issue%22) and follow [your first pull request in about ten minutes](CONTRIBUTING.md#your-first-pull-request-in-about-ten-minutes).
- Questions and ideas go to [Discussions](https://github.com/srpadmanabhuni/agentest/discussions); bugs and wrong verdicts go to the [issue forms](https://github.com/srpadmanabhuni/agentest/issues/new/choose).
- Roles and the path to co-maintainer are on this page; the review timing is the [response promise](CONTRIBUTING.md#response-promise).
