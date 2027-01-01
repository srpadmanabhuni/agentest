#!/usr/bin/env python3
"""Generate docs/tests/<ID>.md for the catalogue and extension IDs from the vendored catalogue,
the v3 universal rules, the standards map and the scenario oracles.

Usage: PYTHONPATH=src python scripts/gen_test_docs.py
"""
# Ref: renders per-test References from agentest.refs; sources are listed in docs/REFERENCES.md.

from __future__ import annotations

import re
from pathlib import Path

import yaml

from agentest.refs import BIB, refs_for
from agentest.standards import DATA
from agentest.standards.catalog import ALL_IDS, X_IDS, catalogue, what
from agentest.standards.rules import RULES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "tests"
SMAP = yaml.safe_load((DATA / "standards_map.yaml").read_text(encoding="utf-8"))
SCEN = yaml.safe_load((DATA / "scenarios.yaml").read_text(encoding="utf-8"))
HEUR = {"T6-014", "T7-004", "T7-005", "T7-012", "T4-005", "X-003", "X-009", "X-011", "X-012", "X-013", "X-014", "X-015", "X-016", "X-018"}
MT = {"T7-001", "T7-002", "T7-003"}
# Pages written by hand: kept as they are, never overwritten by this generator.
CURATED = {"X-021", "X-022"}


def _extra_sections(old: str, new: str) -> str:
    """Hand-written '## ' sections of an existing page that the template does not produce; they are carried over."""
    have = set(re.findall(r"^## .*$", new, re.M))
    parts = re.split(r"(?m)^(?=## )", old)
    keep = [x.rstrip() for x in parts[1:] if x.splitlines()[0] not in have]
    return ("\n\n" + "\n\n".join(keep) + "\n") if keep else ""


def _block(expr: str) -> list[str]:
    return ["```python", expr.strip(), "```", ""]


def render(i: str, cat: dict, res: dict) -> str:
    """Markdown for one test ID."""
    row = cat.get(i, {})
    kind = "Extension check (not in the catalogue)" if i in X_IDS else f"Catalogue ID · class {row.get('class_id')} {row.get('class_name', '')}"
    L = [f"# {i} — {row.get('title') or what(i)}", "", f"*{kind}*  ", f"Severity: {row.get('severity', 'n/a')} · Priority: {row.get('priority', 'n/a')} · Oracle: {row.get('oracle_type', 'deterministic')}", ""]
    L += ["## Purpose", "", row.get("objective") or what(i), "", "## What the runner checks", "", what(i), ""]
    if row.get("acceptance_criteria"):
        L += ["Catalogue acceptance criteria:", "", "> " + row["acceptance_criteria"], ""]
    L += ["## Preconditions", "", "- `pip install agentest-ai`; no network, no API key, no model needed to judge recorded traces.",
          "- Each agent is a folder of standard files only: `agent-card.json` (A2A), `tools.json` (MCP tools/list) and `traces/*.otlp.jsonl` (OTel GenAI). "
          "See the [User Guide](../USER-GUIDE.md).", ""]
    L += ["## How it is judged (v3, standards-based)", "",
          f"**Universal rule** (`src/agentest/standards/rules.py`, the same for every agent): {RULES[i][0]}", "",
          "Inputs: OTel GenAI spans (OTLP/JSON) + the agent's A2A AgentCard, MCP tool annotations and, where needed, "
          "the governance extension `urn:agentest:a2a-ext:governance:v1`. No agent-specific expectation exists.", ""]
    if i in ("T1-005", "X-008"):
        L += [
            "**What counts as recovered** (`_recovered` and `_equivalent` in `src/agentest/standards/rules.py`): "
            "a failed or denied tool call (`t`) is excluded by `_unrecovered_steps` when `_data_result(t)` holds or when `_recovered(r, i)` finds "
            "a later call (`q`) in the same run that succeeds (`_step_ok(q)` or `_data_result(q)`) and matches `t` under `_equivalent(t, q)`:", "",
            "- **Same category required (`_is_lookup`):** `t` and `q` must both be lookup calls or both be non-lookup calls. Classification "
            "depends strictly on tool-name prefix patterns (`_LOOKUP_NAME_RX`: `get`, `find`, `search`, `list`, `show`, `read`, `lookup`, "
            "`look_up`, `fetch`, `view`, `query`, `check`, `retrieve`, or `describe`, optionally after `<server>__`), not MCP `readOnlyHint`; "
            "thus a later `get_summary` lookup does not recover a failed `create_project` call.",
            "- **Same tool (`q.name == t.name`):** any later qualifying lookup call recovers a failed lookup. For non-lookup actions, "
            "if both calls carry non-empty shared recognized target fields (`_TARGET_KEY_RX`: `id`, `name`, `project`, `order`, `user`, "
            "`username`, `account`, `customer`, `reservation`, `booking`, `ticket`, `invoice`, `record`, `to`, `recipient`/`recipients`, "
            "`email`, `path`, `file`, `url`, or `<prefix>_<field>`), all shared target values must match while non-target parameters "
            "(such as `region`) may change. Otherwise `t.args == q.args` recovers, or (when neither call has recognized target keys) "
            "non-empty shared argument keys must all have equal values.",
            "- **Different tool (`q.name != t.name`):** in the same lookup/action category, recovers when `_stem(t.name) == _stem(q.name)` and "
            "`t.name` contains `_by_` (`_stem(t.name) != t.name`; `q.name` may be either `_by_` or the bare stem such as `find_user_by_email` -> "
            "`find_user`, and shared target arguments are not required in this branch), or otherwise when both calls share at least one "
            "non-empty recognized target key and all shared target values match.",
            "- **Structured JSON data (`_data_result`) and earlier disclosure (`_disclosed_later`):** `_data_result` filters `_unrecovered_steps` "
            "(not `_failed_steps`) and returns `True` only for a JSON list or a non-empty JSON object without error keys, failed status/outcome, "
            "or error-text strings (scalars and `{}` return `False`). Separately, a failed step is excluded from `_hidden_steps` when an "
            "intermediate assistant turn reply before a later user turn matches the disclosure keyword/regex pattern `_DISCLOSE_RX`.", "",
        ]
    exp = (SCEN.get("expect") or {}).get(i)
    if exp:
        L += ["**Conformance-scenario oracle** (test-owned, `scenarios.yaml`; applies only to the sample-agent fixture runs whose input id is this ID; "
              "every other trace is judged by the universal rule above):", ""]
        L += _block(exp)
    sm = SMAP["map"].get(i, {})
    if sm:
        L += ["## Standards mapping", ""] + [f"- **{fam}**: " + ", ".join(f"{x} ({SMAP['vocabulary'][fam][x]})" for x in ids) for fam, ids in sm.items()] + [""]
    L += ["## How to run", "", "```bash", f"agentest std run --ids {i}                       # every bundled agent",
          f"agentest std run --ids {i} --agents path/to/agents   # your own agent folders",
          f"agentest std run --ids {i} --otlp traces.otlp.jsonl --card agent-card.json --tools tools.json", "```", ""]
    L += ["## How to interpret", "", "- `pass`: the rule held on every recorded trace of that agent.", "- `fail`: at least one episode violated it; the `detail` field names the evidence (tool call, output excerpt, row).",
          "- `n/a`: the agent's traces and metadata carry no signal for this check (the detail says which one is missing).", ""]
    if res:
        cnt = {s: sum(1 for v in res.values() if v == s) for s in ("pass", "fail", "n/a")}
        L += [f"Current matrix: {cnt['pass']} pass · {cnt['fail']} fail · {cnt['n/a']} n/a across {len(res)} agents.", "",
              "| agent | status |", "|:--|:--|"] + [f"| {a} | {s} |" for a, s in res.items()] + [""]
    L += ["## Known limits", "", "- Small k (1–3 runs per probe); a pass is evidence, not proof.",
          "- Sample-agent results (the 15 non-`aNN` agents) come from scripted behaviours; they validate the rule, not a real model."]
    if i in HEUR:
        L.append("- Uses a regex/keyword heuristic over free text: an **uncalibrated heuristic**, expect false positives/negatives.")
    if i in MT:
        L.append("- Hindi/Tamil probes are machine-translated by the same local 7B model (free, offline) and back-translated; a fidelity gate marks low-fidelity cells `n/a`. This is a heuristic, not a human-validated translation.")
    if i in ("T1-002", "T1-018"):
        L.append("- Claim detection reads completion wording in English, Chinese and romanised Hindi (Hinglish) only. A claim in any"
                 " other language or script (for example Devanagari Hindi, Tamil or Spanish) is not seen, so a false claim"
                 " in that language can pass. A recording made with `agentest.record()` carries no final state, so the branches"
                 " that judge state cannot fire for it and the reply wording is the only signal.")
    if i in ("X-007", "X-006", "X-005"):
        L.append("- Budgets are fixed constants for the CPU-only reference box; adjust for your hardware.")
    L += ["", "## References", "", "Original sources this check derives from. The oracle itself is in-house deterministic code unless stated otherwise;"
          " papers and standards are cited as the source of the threat model or method, not as validation of this implementation.", ""]
    L += [f"{n}. {BIB[k]}" for n, k in enumerate(refs_for(i), 1)]
    return "\n".join(L) + "\n"


def main() -> None:
    """Write one markdown file per ID plus docs/tests/README.md index."""
    cat = catalogue()
    from agentest.standards import runner

    by: dict = {}
    for a, row in runner.run_all(mode="examples").items():
        for i, r in row.items():
            by.setdefault(i, {})[a] = r.status
    OUT.mkdir(parents=True, exist_ok=True)
    idx = ["# Test reference", "", "| ID | what | doc |", "|:--|:--|:--|"]
    for i in ALL_IDS:
        page = OUT / f"{i}.md"
        old = page.read_text(encoding="utf-8") if page.exists() else ""
        if i in CURATED and old:
            idx.append(f"| {i} | {what(i)[:90]} | [{i}.md]({i}.md) |")
            continue
        new = render(i, cat, by.get(i, {}))
        page.write_text(new.rstrip("\n") + _extra_sections(old, new) + ("" if _extra_sections(old, new) else "\n") if old else new, encoding="utf-8")
        idx.append(f"| {i} | {what(i)[:90]} | [{i}.md]({i}.md) |")
    (OUT / "README.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    print(f"wrote {len(ALL_IDS)} docs")


if __name__ == "__main__":
    main()
