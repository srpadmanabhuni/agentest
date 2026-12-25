# changelog.d

**AiEnsured agentest, an Agentic AI Testing platform** keeps released changelog sections stable. New user-visible changes are added here, one short Markdown file per pull request, so two open pull requests do not need to edit the same `## Unreleased` list in `CHANGELOG.md`.

## How to add a fragment

1. Create a file named after the check ID and a short slug, for example `changelog.d/ma-013-escalation.md`. Names based on the issue number or a short slug, such as `changelog.d/322.md`, are still accepted. Naming by check ID keeps two pull requests on the same issue from adding the same file.
2. Put one bullet in it, in the same style as the existing Unreleased list (start the line with `- **Area:**`).
3. Do not edit released sections of `CHANGELOG.md`. You do not need to add your bullet to that file as well.
4. Sign off the commit (`git commit -s`).

At release time a maintainer runs `python scripts/collect_changelog.py`, which prepends these fragments under `## Unreleased`, then follows [RELEASING.md](../RELEASING.md).
