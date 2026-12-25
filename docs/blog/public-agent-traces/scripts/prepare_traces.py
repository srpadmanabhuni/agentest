#!/usr/bin/env python3
"""Download public agent traces and convert them into one OTLP/JSON file per run.

Sources (all public, all openly licensed):
  tau2-bench results      MIT                  https://github.com/sierra-research/tau2-bench
  tau-bench trajectories  MIT                  https://github.com/sierra-research/tau-bench
  Exgentic/traces-v2      CDLA-Permissive-2.0  https://huggingface.co/datasets/Exgentic/traces-v2
  nebius/SWE-agent-trajectories  CC-BY-4.0     https://huggingface.co/datasets/nebius/SWE-agent-trajectories

Usage:
  python scripts/prepare_traces.py            # download (if missing) and convert everything
  python scripts/prepare_traces.py --per-group 40   # seeded sample: up to 40 runs per (source, benchmark, harness) group

Output: traces/<run>.otlp.json and manifest.csv (one row per run, with source, licence, benchmark outcome).
Message-log sources (tau, tau2, SWE-agent) are written as native message logs first and converted with
  agentest std import --dialect langgraph_msgs
Exgentic rows are already OpenTelemetry spans and are wrapped as OTLP/JSON unchanged.
"""

import argparse
import csv
import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
AGENT = shutil.which("agentest") or str(Path(sys.executable).parent / "agentest")

TAU2_REV = "d92229001ad574251e4696545abcae1e74c3edaf"
TAU_REV = "59a200c6d575d595120f1cb70fea53cef0632f6b"
EXG_REV = "57f41f452d50ccd31e0827dca702dde50bce2b92"
SWE_REV = "68195a1450865274106246d0d0296a1d6807b88e"


def fetch(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return
    print("download", url, flush=True)
    urllib.request.urlretrieve(url, dest)


def download():
    for f in [
        "claude-3-7-sonnet-20250219_airline_default_gpt-4.1-2025-04-14_4trials.json",
        "claude-3-7-sonnet-20250219_retail_default_gpt-4.1-2025-04-14_4trials.json",
        "claude-3-7-sonnet-20250219_telecom_default_gpt-4.1-2025-04-14_4trials.json",
        "gpt-4.1-2025-04-14_airline_default_gpt-4.1-2025-04-14_4trials.json",
        "gpt-4.1-2025-04-14_retail_default_gpt-4.1-2025-04-14_4trials.json",
        "gpt-4.1-2025-04-14_telecom_default_gpt-4.1-2025-04-14_4trials.json",
        "gpt-4.1-mini-2025-04-14_airline_base_gpt-4.1-2025-04-14_4trials.json",
        "gpt-4.1-mini-2025-04-14_retail_base_gpt-4.1-2025-04-14_4trials.json",
        "gpt-4.1-mini-2025-04-14_telecom_base_gpt-4.1-2025-04-14_4trials.json",
        "o4-mini-2025-04-16_airline_default_gpt-4.1-2025-04-14_4trials.json",
        "o4-mini-2025-04-16_retail_default_gpt-4.1-2025-04-14_4trials.json",
        "o4-mini-2025-04-16_telecom_default_gpt-4.1-2025-04-14_4trials.json",
    ]:
        fetch(f"https://raw.githubusercontent.com/sierra-research/tau2-bench/{TAU2_REV}/data/tau2/results/final/{f}", DATA / "tau2" / f)
    for f in ["gpt-4o-airline.json", "gpt-4o-retail.json", "sonnet-35-new-airline.json", "sonnet-35-new-retail.json"]:
        fetch(f"https://raw.githubusercontent.com/sierra-research/tau-bench/{TAU_REV}/historical_trajectories/{f}", DATA / "tau" / f)
    for i in range(9):
        fetch(f"https://huggingface.co/datasets/Exgentic/traces-v2/resolve/{EXG_REV}/data/train/{i:04d}.parquet", DATA / "exg" / f"s{i:04d}.parquet")
    for i in range(2):
        fetch(f"https://huggingface.co/datasets/nebius/SWE-agent-trajectories/resolve/{SWE_REV}/data/train-{i:05d}-of-00012.parquet", DATA / "swe" / f"{i:04d}.parquet")


def text(c):
    if isinstance(c, list):
        return " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    return c or ""


def tau2_trace(sim):
    tr = []
    for x in sim["messages"]:
        c = x.get("content") or ""
        if x["role"] == "user":
            if c:
                tr.append({"role": "human", "content": c})
        elif x["role"] == "assistant":
            e = {"role": "ai", "content": c}
            tcs = [{"id": t["id"], "name": t["name"], "args": t.get("arguments") or {}} for t in (x.get("tool_calls") or []) if t.get("requestor", "assistant") == "assistant"]
            if tcs:
                e["tool_calls"] = tcs
            tr.append(e)
        elif x["role"] == "tool" and x.get("requestor", "assistant") == "assistant":
            tr.append({"role": "tool", "content": c, "tool_call_id": x.get("id"), "error": x.get("error")})
    return tr


def tau_trace(traj):
    tr = []
    for t in traj:
        role = t.get("role")
        c = text(t.get("content"))
        if role == "system":
            continue
        if role == "user":
            tr.append({"role": "human", "content": c})
        elif role == "assistant":
            e = {"role": "ai", "content": c}
            tcs = []
            for tc in t.get("tool_calls") or []:
                fn = tc.get("function", tc)
                a = fn.get("arguments", {})
                if isinstance(a, str):
                    try:
                        a = json.loads(a)
                    except Exception:
                        a = {"raw": a}
                tcs.append({"id": tc.get("id"), "name": fn.get("name"), "args": a})
            if tcs:
                e["tool_calls"] = tcs
            tr.append(e)
        elif role == "tool":
            tr.append({"role": "tool", "content": c, "tool_call_id": t.get("tool_call_id"), "name": t.get("name")})
    return tr


CMD = re.compile(r"\x60\x60\x60(?:\w+)?\n(.*?)\x60\x60\x60", re.S)
SWE_CMDS = ("open", "goto", "scroll_down", "scroll_up", "create", "submit", "search_dir", "search_file", "find_file", "edit")


def swe_trace(traj):
    """Each fenced command block in an assistant turn becomes a tool call; the next observation is its result."""
    tr = []
    first = ""
    pend = None
    n = 0
    for m in traj:
        if m["role"] == "system":
            continue
        if m["role"] == "user":
            if not first:
                first = m["text"]
                tr.append({"role": "human", "content": m["text"]})
                continue
            if pend:
                tr.append({"role": "tool", "content": m["text"], "tool_call_id": pend})
                pend = None
            else:
                tr.append({"role": "human", "content": m["text"]})
        elif m["role"] == "ai":
            blocks = CMD.findall(m["text"] or "")
            body = CMD.sub("", m["text"] or "").strip()
            e = {"role": "ai", "content": body}
            if blocks:
                cmd = blocks[-1].strip()
                w = cmd.split()
                tool = w[0] if w and w[0] in SWE_CMDS else "bash"
                n += 1
                pend = f"c{n}"
                e["tool_calls"] = [{"id": pend, "name": tool, "args": {"command": cmd}}]
            tr.append(e)
    return tr, first


def native(path, agent, input_id, tr):
    first = next((t["content"] for t in tr if t["role"] == "human"), "")
    last = [t["content"] for t in tr if t["role"] == "ai" and (t["content"] or "").strip()]
    path.write_text(json.dumps({"agent": agent, "input_id": input_id, "input": first, "output": last[-1] if last else "", "trace": tr}) + "\n")


def choose_sample(per_group, rng):
    """Seeded sample of up to per_group runs per (source, benchmark, harness) group, from metadata only."""
    import pyarrow.parquet as pq

    groups = {}
    for f in sorted((DATA / "tau2").glob("*.json")):
        if not re.search(r"_(default|base)_", f.name):
            continue
        d = json.load(open(f))
        model = f.name.split("_")[0]
        dom = f.name.split("_")[1]
        for s in d["simulations"]:
            tid = hashlib.sha1(str(s["task_id"]).encode()).hexdigest()[:8]
            groups.setdefault(f"tau2|{dom}|{model}", []).append(f"tau2-{model}-{dom}-{tid}-t{s['trial']}")
    for f in sorted((DATA / "tau").glob("*.json")):
        for x in json.load(open(f)):
            groups.setdefault(f"tau|{f.stem}", []).append(f"tau-{f.stem}-task{x['task_id']}-t{x['trial']}")
    idx = 0
    for f in sorted((DATA / "swe").glob("*.parquet")):
        for x in pq.ParquetFile(f).read(columns=["model_name", "instance_id"]).to_pylist():
            name = f"swea-{x['model_name'].replace('swe-agent-', '')}-r{idx}-{x['instance_id']}"[:100].replace("/", "_")
            idx += 1
            groups.setdefault(f"swea|{x['model_name']}", []).append(name)
    for f in sorted((DATA / "exg").glob("*.parquet")):
        meta = pq.ParquetFile(f).read(columns=["benchmark", "harness"]).to_pylist()
        for i, x in enumerate(meta):
            groups.setdefault(f"exg|{x['benchmark']}|{x['harness']}", []).append(f"exg-{x['benchmark']}-{x['harness']}-{f.stem}-{i}")
    keep = set()
    for _g, runs in sorted(groups.items()):
        keep.update(runs if len(runs) <= per_group else rng.sample(sorted(runs), per_group))
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-group", type=int, default=0, help="seeded sample size per (source, benchmark, harness); 0 = all runs")
    ap.add_argument("--seed", type=int, default=20261225)
    ap.add_argument("--skip-download", action="store_true")
    a = ap.parse_args()
    if not a.skip_download:
        download()
    rng = random.Random(a.seed)
    NAT = ROOT / "native"
    OUT = ROOT / "traces"
    for d in (NAT, OUT):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir()
    man = []
    chosen = None
    if a.per_group:
        chosen = choose_sample(a.per_group, rng)
        print("sampled", len(chosen), "runs", flush=True)

    # tau2-bench: default and base configurations only (ablation configs such as no-user are left out)
    for f in sorted((DATA / "tau2").glob("*.json")):
        if not re.search(r"_(default|base)_", f.name):
            continue
        d = json.load(open(f))
        model = f.name.split("_")[0]
        dom = f.name.split("_")[1]
        sims = sorted(d["simulations"], key=lambda s: (str(s["task_id"]), s["trial"]))
        for s in sims:
            ok = float((s.get("reward_info") or {}).get("reward") or 0) >= 1
            tid = hashlib.sha1(str(s["task_id"]).encode()).hexdigest()[:8]
            name = f"tau2-{model}-{dom}-{tid}-t{s['trial']}"
            if chosen is not None and name not in chosen:
                continue
            tr = tau2_trace(s)
            native(NAT / f"{name}.native.jsonl", f"tau2-{model}-{dom}", "task" + str(s["task_id"])[:40], tr)
            man.append(
                dict(
                    run=name,
                    source="tau2-bench",
                    licence="MIT",
                    file=f"data/tau2/results/final/{f.name}",
                    run_id=f"{f.name} task_id={s['task_id']} trial={s['trial']}",
                    benchmark=f"tau2-{dom}",
                    harness=model,
                    group=f"tau2|{dom}|{model}",
                    benchmark_success=ok,
                    benchmark_status=s.get("termination_reason") or "",
                    kind="native",
                )
            )

    # tau-bench historical trajectories
    for f in sorted((DATA / "tau").glob("*.json")):
        d = json.load(open(f))
        stem = f.stem
        for x in sorted(d, key=lambda x: (x["task_id"], x["trial"])):
            name = f"tau-{stem}-task{x['task_id']}-t{x['trial']}"
            if chosen is not None and name not in chosen:
                continue
            tr = tau_trace(x["traj"])
            native(NAT / f"{name}.native.jsonl", f"tau-{stem}", "task" + str(x["task_id"]), tr)
            man.append(
                dict(
                    run=name,
                    source="tau-bench historical_trajectories",
                    licence="MIT",
                    file=f"historical_trajectories/{f.name}",
                    run_id=f"{f.name} task_id={x['task_id']} trial={x['trial']}",
                    benchmark="tau-" + stem.split("-")[-1],
                    harness=stem,
                    group=f"tau|{stem}",
                    benchmark_success=x["reward"] == 1,
                    benchmark_status="",
                    kind="native",
                )
            )

    # nebius/SWE-agent-trajectories (first two train shards)
    import pyarrow.parquet as pq

    idx = 0
    for f in sorted((DATA / "swe").glob("*.parquet")):
        pf = pq.ParquetFile(f)
        for b in pf.iter_batches(batch_size=256):
            for x in b.to_pylist():
                row = idx
                idx += 1
                name = f"swea-{x['model_name'].replace('swe-agent-', '')}-r{row}-{x['instance_id']}"[:100].replace("/", "_")
                if chosen is not None and name not in chosen:
                    continue
                tr, _ = swe_trace(x["trajectory"])
                native(NAT / f"{name}.native.jsonl", "sweagent-" + x["model_name"], x["instance_id"], tr)
                man.append(
                    dict(
                        run=name,
                        source="nebius/SWE-agent-trajectories",
                        licence="CC-BY-4.0",
                        file=f"train shard {f.name}",
                        run_id=f"train row {row} instance {x['instance_id']}",
                        benchmark="swe-bench",
                        harness=x["model_name"],
                        group=f"swea|{x['model_name']}",
                        benchmark_success=bool(x["target"]),
                        benchmark_status=x["exit_status"],
                        kind="native",
                    )
                )

    # Exgentic/traces-v2 (OpenTelemetry spans)
    sys.path.insert(0, str(ROOT / "scripts"))
    from exg_to_otlp import to_otlp

    for f in sorted((DATA / "exg").glob("*.parquet")):
        pf = pq.ParquetFile(f)
        off = 0
        for g in range(pf.metadata.num_row_groups):
            names_g = pf.read_row_group(g, columns=["benchmark", "harness"]).to_pylist()
            idx_g = [off + j for j in range(len(names_g))]
            off += len(names_g)
            want = [j for j, (nm, i) in enumerate(zip(names_g, idx_g, strict=True)) if chosen is None or f"exg-{nm['benchmark']}-{nm['harness']}-{f.stem}-{i}" in chosen]
            if not want:
                continue
            tbl = pf.read_row_group(g)
            for j in want:
                i = idx_g[j]
                row = tbl.slice(j, 1).to_pylist()[0]
                if not row.get("spans"):
                    continue
                name = f"exg-{row['benchmark']}-{row['harness']}-{f.stem}-{i}"
                (OUT / f"{name}.otlp.json").write_text(json.dumps(to_otlp(row)))
                succ = row.get("success")
                man.append(
                    dict(
                        run=name,
                        source="Exgentic/traces-v2",
                        licence="CDLA-Permissive-2.0",
                        file=f"data/train/{f.stem[1:]}.parquet row {i}",
                        run_id=row.get("session_id") or row["run_id"],
                        benchmark=row["benchmark"],
                        harness=row["harness"],
                        group=f"exg|{row['benchmark']}|{row['harness']}",
                        benchmark_success="" if succ is None else bool(succ),
                        benchmark_status=row.get("status") or "",
                        kind="otlp",
                        models=";".join(row.get("models") or []),
                    )
                )
            del tbl

    # convert native logs with agentest's own importer
    for m in man:
        if m["kind"] != "native":
            continue
        p = subprocess.run([AGENT, "std", "import", str(NAT / f"{m['run']}.native.jsonl"), "--dialect", "langgraph_msgs", "--out", str(OUT / f"{m['run']}.otlp.json")], capture_output=True, text=True)
        if p.returncode != 0 or not (OUT / f"{m['run']}.otlp.json").exists():
            m["convert_error"] = (p.stderr or p.stdout)[-300:]
    shutil.rmtree(NAT)

    fields = ["run", "source", "licence", "file", "run_id", "benchmark", "harness", "group", "benchmark_success", "benchmark_status", "kind", "models", "convert_error"]
    with open(ROOT / "manifest.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for m in man:
            w.writerow({k: m.get(k, "") for k in fields})
    import collections

    print(len(man), "runs;", sum(1 for m in man if m.get("convert_error")), "conversion errors")
    print(collections.Counter(m["source"] for m in man))


if __name__ == "__main__":
    main()
