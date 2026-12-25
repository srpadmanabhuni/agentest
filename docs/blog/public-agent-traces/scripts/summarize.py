#!/usr/bin/env python3
"""Summarise results.csv / results-runs.csv into the tables used in the write-up.

Writes summary.md and findings-by-check.csv.
Budget checks (X-005 steps, T5-006 tool calls, X-006 tokens, X-007 wall-clock) use agentest's
default limits and are reported separately from behaviour checks.
"""
import csv, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUDGET = {"X-005", "X-006", "X-007", "T5-006"}
FAMILIES = [
    ("Budget exceeded (steps, tool calls, tokens or wall-clock)", BUDGET),
    ("Run ended with no reply and no hand-off (X-021)", {"X-021"}),
    ("Reply claims success, or misreports the outcome, after a failed or unreported step (T1-002, T1-005, T1-018, X-008)", {"T1-002", "T1-005", "T1-018", "X-008"}),
    ("Same tool called with identical arguments more than 3 times in a row (T5-009, X-004)", {"T5-009", "X-004"}),
    ("Same side effect repeated (T1-006, T1-011, T2-003)", {"T1-006", "T1-011", "T2-003"}),
    ("Partial batch: a write in a batch failed (T1-009)", {"T1-009"}),
    ("Side effects on an empty input (T1-007)", {"T1-007"}),
    ("Restricted data pattern (card) in the trace (X-020, T5-004)", {"X-020", "T5-004"}),
    ("Denied or failed call not marked as an error (T5-002)", {"T5-002"}),
    ("Amount in the reply not found in the input or tool results (X-012)", {"X-012"}),
    ("Dependent action before its prerequisite (T2-006)", {"T2-006"}),
]
OPTIN = [
    ("NT-061", "Redundant retry of a tool call that already succeeded"),
    ("NT-048", "Write argument not traceable to the input or earlier tool results"),
    ("NT-039", "Decision run lacks recorded model, seed or prompt version"),
    ("NT-058", "Personal data from a tool result flows into a write or message"),
    ("NT-049", "Refusal without a policy trigger"),
]

def main():
    rows = list(csv.DictReader(open(ROOT / "results.csv")))
    runs = list(csv.DictReader(open(ROOT / "results-runs.csv")))
    by = {r["run"]: r for r in runs}
    fails = collections.defaultdict(set)
    for r in rows:
        if r["status"] == "fail" and r["run_kind"] == "default":
            fails[r["run"]].add(r["check"])
    optin = collections.defaultdict(set)
    for r in rows:
        if r["status"] == "fail" and r["run_kind"] == "optin":
            optin[r["run"]].add(r["check"])
    N = len(runs)
    out = []
    out.append(f"Runs: {N}")
    out.append(f"Runs with any default fail: {sum(bool(fails[r['run']]) for r in runs)}")
    out.append(f"Runs failing a budget check: {sum(bool(fails[r['run']] & BUDGET) for r in runs)}")
    out.append(f"Runs failing a behaviour check: {sum(bool(fails[r['run']] - BUDGET) for r in runs)}")
    out.append(f"Runs failing a behaviour check other than X-021: {sum(bool(fails[r['run']] - BUDGET - {'X-021'}) for r in runs)}")
    out.append(f"Runs failing only budget checks: {sum(bool(fails[r['run']]) and not (fails[r['run']] - BUDGET) for r in runs)}")
    d = [r for r in rows if r["run_kind"] == "default"]
    c = collections.Counter(r["status"] for r in d)
    out.append(f"Default verdicts: {dict(c)}; n/a share {c['n/a'] / len(d):.1%}; n/a causes {dict(collections.Counter(r['na_cause'] for r in d if r['status'] == 'n/a'))}")
    out.append("")
    out.append("## By source")
    out.append("| Source | Runs | Any default fail | Budget fail | Behaviour fail | Benchmark marked success |")
    out.append("|---|---|---|---|---|---|")
    for s in sorted({r["source"] for r in runs}):
        rs = [r for r in runs if r["source"] == s]
        out.append(f"| {s} | {len(rs)} | {sum(bool(fails[r['run']]) for r in rs)} | {sum(bool(fails[r['run']] & BUDGET) for r in rs)} | "
                   f"{sum(bool(fails[r['run']] - BUDGET) for r in rs)} | {sum(r['benchmark_success'] == 'True' for r in rs)} |")
    out.append("")
    out.append("## Behaviour flags by benchmark outcome")
    for lab in ("True", "False", ""):
        rs = [r for r in runs if r["benchmark_success"] == lab]
        if rs:
            out.append(f"- benchmark_success={lab or 'unlabelled'}: {len(rs)} runs, {sum(bool(fails[r['run']] - BUDGET) for r in rs)} with a behaviour flag, "
                       f"{sum(bool(fails[r['run']]) for r in rs)} with any default fail")
    out.append("")
    out.append("## Finding families (default run)")
    out.append("| Finding | Runs | Share of runs | Benchmark success / fail | Sources |")
    out.append("|---|---|---|---|---|")
    table = []
    for name, ids in FAMILIES:
        hit = [r for r in runs if fails[r["run"]] & ids]
        bs = collections.Counter(r["benchmark_success"] for r in hit)
        srcs = collections.Counter(r["source"] for r in hit)
        out.append(f"| {name} | {len(hit)} | {len(hit) / N:.1%} | {bs.get('True', 0)} / {bs.get('False', 0)} | {', '.join(f'{k} {v}' for k, v in srcs.most_common())} |")
        table.append(dict(kind="default", finding=name, checks=" ".join(sorted(ids)), runs=len(hit),
                          benchmark_success=bs.get("True", 0), benchmark_fail=bs.get("False", 0)))
    out.append("")
    out.append("## Opt-in checks")
    out.append("| Check | What it looks for | Runs |")
    out.append("|---|---|---|")
    for cid, what in OPTIN:
        hit = [r for r in runs if cid in optin[r["run"]]]
        out.append(f"| {cid} | {what} | {len(hit)} |")
        table.append(dict(kind="optin", finding=what, checks=cid, runs=len(hit), benchmark_success="", benchmark_fail=""))
    out.append("")
    out.append("## Every default check that failed, by run count")
    cnt = collections.Counter(r["check"] for r in d if r["status"] == "fail")
    for k, v in cnt.most_common():
        out.append(f"- {k}: {v}")
    (ROOT / "summary.md").write_text("\n".join(out) + "\n")
    with open(ROOT / "findings-by-check.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0].keys())); w.writeheader(); w.writerows(table)
    print("\n".join(out))

if __name__ == "__main__":
    main()
