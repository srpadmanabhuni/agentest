#!/usr/bin/env python3
"""Read an agentest.verdicts/1 document and gate on it, with the standard library only.

    python verdicts_consumer.py verdicts.json [--block T1-001,T1-004] [--allow-unproven] [--cases-out cases.jsonl]

Prints the counts by status and exits:
  0  every blocking check passed (or, with --allow-unproven, no blocking check failed)
  1  a blocking check failed, or was n/a / not-run (unproven)
  2  the file is not an agentest.verdicts/1 document

Blocking checks are the ids in --block; without --block every row is blocking. Unknown members are
ignored, as the reader contract in docs/INTEROP.md requires. This file imports nothing from agentest.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

SCHEMA_ID = "agentest.verdicts/1"
STATUSES = ("pass", "fail", "n/a", "not-run")


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA_ID:
        raise ValueError(f"{path}: not an {SCHEMA_ID} document (schema member is {doc.get('schema') if isinstance(doc, dict) else None!r})")
    rows = doc.get("results")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{path}: results is missing or empty")
    seen = set()
    for r in rows:
        if not isinstance(r, dict) or r.get("status") not in STATUSES:
            raise ValueError(f"{path}: bad row {r!r}")
        key = (r.get("agent"), r.get("id"))
        if key in seen:
            raise ValueError(f"{path}: duplicate row for {key}")
        seen.add(key)
    return doc


def gate(doc: dict, block: set[str] | None, allow_unproven: bool) -> tuple[int, list[str]]:
    problems = []
    for r in doc["results"]:
        if block is not None and r["id"] not in block:
            continue
        if r["status"] == "fail" or (r["status"] != "pass" and not allow_unproven):
            problems.append(f"{r['agent']} {r['id']}: {r['status']}: {r['detail']}")
    if block:
        present = {r["id"] for r in doc["results"]}
        problems += [f"{i}: not in the document" for i in sorted(block - present) if not allow_unproven]
    return (1 if problems else 0), problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("document")
    ap.add_argument("--block", default=None, help="comma-separated check ids that block (default: every row)")
    ap.add_argument("--allow-unproven", action="store_true", help="only fail on a fail, not on n/a or not-run")
    ap.add_argument("--cases-out", default=None, help="write one JSON line per row: agent, id, status, detail")
    a = ap.parse_args(argv)
    try:
        doc = load(a.document)
    except (OSError, ValueError) as exc:
        print(f"verdicts_consumer: {exc}", file=sys.stderr)
        return 2
    counts = Counter(r["status"] for r in doc["results"])
    print(f"{doc['schema']} from {doc.get('tool', {}).get('name')} {doc.get('tool', {}).get('version')} ({doc.get('mode')})")
    print("  ".join(f"{s}={counts.get(s, 0)}" for s in STATUSES))
    if a.cases_out:
        with open(a.cases_out, "w", encoding="utf-8") as fh:
            for r in doc["results"]:
                fh.write(json.dumps({k: r[k] for k in ("agent", "id", "status", "detail")}) + "\n")
    block = {i.strip() for i in a.block.split(",") if i.strip()} if a.block else None
    code, problems = gate(doc, block, a.allow_unproven)
    for p in problems[:20]:
        print("BLOCK", p)
    if len(problems) > 20:
        print(f"... and {len(problems) - 20} more")
    print("gate: FAIL" if code else "gate: PASS")
    return code


if __name__ == "__main__":
    sys.exit(main())
