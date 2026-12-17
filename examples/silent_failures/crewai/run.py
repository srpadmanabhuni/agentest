"""Run the refund crew and write the trace agentest judges.

    python run.py --scenario approved --out out/approved.otlp.json        # live crew (pip install crewai), offline
    python run.py --replay recorded/approved.events.jsonl --out out/approved.otlp.json   # no CrewAI needed

    agentest std run --otlp out/approved.otlp.json --card agent/agent-card.json --tools agent/tools.json

``--record FILE`` also saves the live run's event log, which ``--replay`` reads. The two recorded logs in ``recorded/``
come from live runs of this crew, so CI judges the same spans without installing CrewAI.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from bridge import CrewSpanBridge, replay  # noqa: E402


def run_live(scenario: str) -> CrewSpanBridge:
    from crew import REQUEST, build_crew

    bridge = CrewSpanBridge(f"refund-{scenario}", service="refund_crew")
    bridge.attach()
    crew = build_crew(scenario, bridge)
    crew.kickoff(inputs={"request": REQUEST})
    bridge.flush()  # only waits when the bus has no inline handlers
    return bridge


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--scenario", choices=["approved", "skip_approval"], default="approved")
    ap.add_argument("--replay", default=None, metavar="EVENTS", help="replay a recorded event log instead of running the crew")
    ap.add_argument("--record", default=None, metavar="EVENTS", help="also write the live run's event log here")
    ap.add_argument("--out", default="out/crew.otlp.json", help="OTLP/JSON trace to write")
    a = ap.parse_args(argv)
    if a.replay:
        name = Path(a.replay).name.split(".", 1)[0]
        bridge = replay(a.replay, CrewSpanBridge(f"refund-{name}", service="refund_crew"))
    else:
        bridge = run_live(a.scenario)
        if a.record:
            bridge.write_events(a.record)
    out = bridge.write(a.out)
    print(f"wrote {out} ({len(bridge.spans)} spans, trace {bridge.trace_id[:8]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
