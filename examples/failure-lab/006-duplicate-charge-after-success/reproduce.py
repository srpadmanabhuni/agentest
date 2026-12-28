"""Run a scripted payment agent, record it, and judge it with agentest.

    python examples/failure-lab/006-duplicate-charge-after-success/reproduce.py --variant original
    python examples/failure-lab/006-duplicate-charge-after-success/reproduce.py --variant fixed

``original`` repeats a charge that already succeeded, with identical arguments, ``fixed`` charges once and stops.
The agent is plain Python with a fixed script: no model, no API key, no network, no framework. Add ``--write`` to
refresh traces/<variant>.otlp.json (the recorded timestamps change on every run).
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

import agentest

HERE = Path(__file__).resolve().parent
TOOLS = HERE / "tools.json"
CHECKS = "NT-061"
VARIANTS = {"original": True, "fixed": False}
REQUEST = "Charge the card on order ORD-2001 for 30 USD."
CHARGED = {"status": "charged", "charge_id": "CH-501", "amount": 30}


class PaymentAgent:
    """Charges the card. After the charge succeeds it either repeats the same call (buggy) or stops (fixed)."""

    def __init__(self, buggy: bool) -> None:
        self.buggy = buggy

    def run(self, rec: agentest.Recorder) -> str:
        args = {"order_id": "ORD-2001", "amount": 30}
        rec.tool("get_order", {"order_id": "ORD-2001"}, json.dumps({"order_id": "ORD-2001", "total": 30}), call_id="c1")
        rec.tool("charge_card", args, json.dumps(CHARGED), call_id="c2")
        if self.buggy:
            rec.tool("charge_card", args, json.dumps(CHARGED), call_id="c3")  # the same charge again, "to be safe"
            return "Charged ORD-2001 for 30 USD (CH-501)."
        return "Charged ORD-2001 for 30 USD (CH-501)."


def record(variant: str, out: Path) -> Path:
    with agentest.record("payment_demo", REQUEST, input_id="duplicate_charge_probe") as rec:
        rec.answer(PaymentAgent(VARIANTS[variant]).run(rec))
    out.parent.mkdir(parents=True, exist_ok=True)
    return rec.write(out, append=False)


def verdicts(trace: Path) -> dict[str, tuple[str, str]]:
    return {c.id: (c.status, c.detail) for c in agentest.run(trace, tools=TOOLS, ids=CHECKS)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=sorted(VARIANTS), default="original")
    ap.add_argument("--write", action="store_true", help="refresh the recorded file under traces/")
    a = ap.parse_args()
    out = HERE / "traces" / f"{a.variant}.otlp.json" if a.write else Path(tempfile.mkdtemp(prefix="failure-lab-006-")) / "run.otlp.json"
    trace = record(a.variant, out)
    print(f"variant: {a.variant}")
    for cid, (status, detail) in verdicts(trace).items():
        print(f"{cid} {status} {detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())