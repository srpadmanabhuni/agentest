#!/usr/bin/env python3
"""Print a "Thank you, contributors" section for the next release notes.

Lists every outside author whose pull request was merged since the previous
release, split into first-time contributors (their first merged pull request
in this repository landed in that window) and returning contributors.

Usage:
  python scripts/release_thanks.py                 # since the latest release tag
  python scripts/release_thanks.py --since v3.10.0 # since a given tag
  python scripts/release_thanks.py --since 2026-12-13T15:08:00Z

Reads merged pull requests with the GitHub CLI (`gh`), which must be installed
and signed in. It only prints Markdown: it does not edit files, create tags or
publish a release. Paste the output into the "Thank you, contributors" section
of the release notes draft (see docs/RELEASE_NOTES_TEMPLATE.md).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict

REPO = "srpadmanabhuni/agentest"
# The owner and bots are not listed as outside contributors.
MAINTAINERS = {"srpadmanabhuni", "srinivastestaing"}


def gh_json(args: list[str]):
    out = subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def merged_pull_requests() -> list[dict]:
    prs: list[dict] = []
    page = 1
    while True:
        batch = gh_json(["api", f"repos/{REPO}/pulls?state=closed&per_page=100&page={page}"])
        if not batch:
            break
        prs.extend(p for p in batch if p.get("merged_at"))
        if len(batch) < 100:
            break
        page += 1
    return sorted(prs, key=lambda p: p["merged_at"])


def since_time(since: str | None) -> tuple[str, str]:
    if since is None:
        since = gh_json(["api", f"repos/{REPO}/releases/latest"])["tag_name"]
    if since.startswith("v"):
        commit = gh_json(["api", f"repos/{REPO}/commits/{since}"])
        return since, commit["commit"]["committer"]["date"]
    return since, since


def is_outside(login: str) -> bool:
    return login not in MAINTAINERS and not login.endswith("[bot]")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", help="tag (vX.Y.Z) or UTC timestamp to start from; default: latest release tag")
    args = ap.parse_args()

    label, start = since_time(args.since)
    prs = merged_pull_requests()

    first_merge: dict[str, str] = {}
    for p in prs:
        first_merge.setdefault(p["user"]["login"], p["merged_at"])

    window: dict[str, list[int]] = defaultdict(list)
    for p in prs:
        login = p["user"]["login"]
        if p["merged_at"] > start and is_outside(login):
            window[login].append(p["number"])

    first = sorted((u for u in window if first_merge[u] > start), key=str.lower)
    returning = sorted((u for u in window if first_merge[u] <= start), key=str.lower)

    def line(u: str) -> str:
        links = ", ".join(f"[#{n}](https://github.com/{REPO}/pull/{n})" for n in sorted(window[u]))
        return f"- [@{u}](https://github.com/{u}): {links}"

    print("## Thank you, contributors")
    print()
    if not window:
        print(f"No outside pull requests have been merged since {label}.")
        return 0
    n = len(window)
    print(
        f"Thank you to the {n} contributor{'s' if n != 1 else ''} whose pull requests were merged since {label}. "
        "Every merged pull request is listed in "
        f"[CONTRIBUTORS.md](https://github.com/{REPO}/blob/main/CONTRIBUTORS.md)."
    )
    if first:
        print()
        print(f"**First-time contributors ({len(first)})**")
        print()
        for u in first:
            print(line(u))
    if returning:
        print()
        print(f"**Returning contributors ({len(returning)})**")
        print()
        for u in returning:
            print(line(u))
    print()
    print(f"New here? Pick a [good first issue](https://github.com/{REPO}/labels/good%20first%20issue).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
