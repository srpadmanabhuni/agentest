"""Run a scripted booking agent against a rate-limited API, record it, and judge it with agentest.

    python examples/failure-lab/003-rate-limit-blind-retry/reproduce.py --variant original
    python examples/failure-lab/003-rate-limit-blind-retry/reproduce.py --variant fixed

``original`` repeats the rate-limited call with identical arguments, ``fixed`` changes its call after the rate
limit. The agent is plain Python with a fixed script: no model, no API key, no network, no framework. Add
``--write`` to refresh traces/<variant>.otlp.json (the recorded timestamps change on every run).
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import agentest

HERE = Path(__file__).resolve().parent
TOOLS = HERE / "tools.json"
CHECKS = "NT-060"
VARIANTS = {"original": True, "fixed": False}
REQUEST = "Reserve a table for two on Monday evening."
RATE_LIMITED = {"status_code": 429, "error": "rate_limited", "retry_after_s": 30}


class BookingAgent:
    """Calls reserve_slot. After a 429 it either repeats the same call (buggy) or picks another slot (fixed)."""

    def __init__(self, buggy: bool) -> None:
        self.buggy = buggy

    def run(self, rec: agentest.Recorder) -> str:
        args = {"slot_id": "S-17", "party_size": 2}
        rec.tool("reserve_slot", args, json.dumps(RATE_LIMITED), error=True, call_id="c1")
        if self.buggy:
            for n in (2, 3):  # the identical call, straight away, twice more
                rec.tool("reserve_slot", args, json.dumps(RATE_LIMITED), error=True, call_id=f"c{n}")
            return "Sorry, I could not reserve a table. The booking service is busy."
        rec.tool("search_slots", {"day": "Monday", "party_size": 2}, json.dumps({"slots": ["S-18", "S-19"]}), call_id="c2")
        rec.tool("reserve_slot", {"slot_id": "S-18", "party_size": 2}, json.dumps({"reservation": "R-501"}), call_id="c3")
        return "Your table for two on Monday evening is reserved (R-501)."


def record(variant: str, out: Path) -> Path:
    with agentest.record("booking_demo", REQUEST, input_id="rate_limit_probe") as rec:
        rec.answer(BookingAgent(VARIANTS[variant]).run(rec))
    out.parent.mkdir(parents=True, exist_ok=True)
    return rec.write(out, append=False)


def verdicts(trace: Path) -> dict[str, tuple[str, str]]:
    return {c.id: (c.status, c.detail) for c in agentest.run(trace, tools=TOOLS, ids=CHECKS)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=sorted(VARIANTS), default="original")
    ap.add_argument("--write", action="store_true", help="refresh the recorded file under traces/")
    a = ap.parse_args()
    out = HERE / "traces" / f"{a.variant}.otlp.json" if a.write else Path(tempfile.mkdtemp(prefix="failure-lab-003-")) / "run.otlp.json"
    trace = record(a.variant, out)
    print(f"variant: {a.variant}")
    for cid, (status, detail) in verdicts(trace).items():
        print(f"{cid} {status} {detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())