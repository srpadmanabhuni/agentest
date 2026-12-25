#!/usr/bin/env python3
"""Run agentest over every converted trace in traces/ and collect the verdicts.

For each run:
  1. agentest init <trace>            writes agentest.yaml, the declaration, from the trace itself
  2. tools that init leaves unclassified are classified by one fixed name rule (below)
  3. agentest std run --otlp <trace>  default checks
  4. agentest std run --otlp <trace> --ids NT   opt-in checks

Outputs: results.csv (one row per run and check), results-runs.csv (one row per run), verdicts.json.
"""

import csv
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
AGENT = shutil.which("agentest") or str(Path(sys.executable).parent / "agentest")
WORK = ROOT / "work"
# Fixed rule, applied only to tools that 'agentest init' leaves unclassified ({}):
# a tool whose name (after any app__ prefix) starts with one of these verbs is a write; any other is a read.
WRITE = re.compile(
    r"^(book|cancel|update|modify|exchange|return|send|transfer|create|delete|edit|set|add|remove|"
    r"submit|refuel|resume|suspend|enable|disable|change|toggle|reset|reseat|grant|make|apply|write|put|post|pay)",
    re.I,
)


def verdicts(p):
    j = json.load(open(p))
    j = j.get("results", j)
    row = next(iter(j.values()))
    return row


def one(m):
    n = m["run"]
    d = WORK / n
    d.mkdir(parents=True, exist_ok=True)
    t = ROOT / "traces" / f"{n}.otlp.json"
    subprocess.run([AGENT, "init", str(t), "--out", str(d / "agentest.yaml"), "--force"], capture_output=True, text=True)
    decl = yaml.safe_load((d / "agentest.yaml").read_text()) if (d / "agentest.yaml").exists() else {}
    decl = decl or {}
    tools = {}
    for k, v in (decl.get("tools") or {}).items():
        if v:
            tools[k] = v
            continue
        verb = k.rsplit("__", 1)[-1]
        tools[k] = {"destructive": True} if WRITE.match(verb) else {"read_only": True}
    decl["tools"] = tools
    (d / "agentest.yaml").write_text(yaml.safe_dump(decl, sort_keys=False))
    out = {}
    for tag, extra in (("default", []), ("optin", ["--ids", "NT"])):
        jp = d / f"v-{tag}.json"
        if jp.exists():
            jp.unlink()
        p = subprocess.run([AGENT, "std", "run", "--otlp", str(t), "--declaration", str(d / "agentest.yaml"), "--json", str(jp)] + extra, capture_output=True, text=True, timeout=900)
        out[tag] = verdicts(jp) if jp.exists() else {"_error": (p.stderr or p.stdout)[-300:]}
    return n, out


def main():
    man = list(csv.DictReader(open(ROOT / "manifest.csv")))
    workers = int(os.environ.get("WORKERS", "4"))
    with ThreadPoolExecutor(workers) as ex:
        res = dict(ex.map(one, man))
    json.dump(res, open(ROOT / "verdicts.json", "w"))
    rows = []
    runrows = []
    for m in man:
        r = res[m["run"]]
        fails = {"default": [], "optin": []}
        for tag in ("default", "optin"):
            v = r[tag]
            if "_error" in v:
                continue
            for cid, x in v.items():
                if tag == "optin" and not (cid.startswith("NT") or cid in ("T1-020", "T1-021")):
                    continue  # the opt-in run repeats the default checks; keep only the opt-in ones
                rows.append(
                    dict(
                        run=m["run"],
                        source=m["source"],
                        benchmark=m["benchmark"],
                        harness=m["harness"],
                        benchmark_success=m["benchmark_success"],
                        benchmark_status=m["benchmark_status"],
                        run_kind=tag,
                        check=cid,
                        status=x.get("status"),
                        na_cause=x.get("na_cause", ""),
                        detail=(x.get("detail") or "").replace("\n", " ")[:500],
                    )
                )
                if x.get("status") == "fail":
                    fails[tag].append(cid)
        runrows.append(
            dict(
                run=m["run"],
                source=m["source"],
                benchmark=m["benchmark"],
                harness=m["harness"],
                benchmark_success=m["benchmark_success"],
                benchmark_status=m["benchmark_status"],
                default_fail_checks=" ".join(sorted(fails["default"])),
                optin_fail_checks=" ".join(sorted(fails["optin"])),
                n_default_fail=len(fails["default"]),
                n_optin_fail=len(fails["optin"]),
                error=r["default"].get("_error", "") if isinstance(r["default"], dict) else "",
            )
        )
    with open(ROOT / "results.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    with open(ROOT / "results-runs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(runrows[0].keys()))
        w.writeheader()
        w.writerows(runrows)
    errs = sum(1 for x in runrows if x["error"])
    print(len(runrows), "runs;", errs, "errors;", sum(1 for x in runrows if x["n_default_fail"]), "runs with a default fail;", sum(1 for x in runrows if x["n_optin_fail"]), "runs with an opt-in fail")


if __name__ == "__main__":
    main()
