#!/usr/bin/env bash
# Reproduce the end-to-end showcase offline: no API key, no model, no LLM judge.
# Records the clean and the broken refund_desk traces, checks them against the committed
# traces, then judges both with agentest and checks the verdicts against reports/*.json.
#
#   ./run.sh            check against the committed traces and reports
#   ./run.sh --refresh  rewrite the committed traces and reports with this run's output
set -euo pipefail
cd "$(dirname "$0")"

REFRESH=0
[ "${1:-}" = "--refresh" ] && REFRESH=1
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "agentest version: $(agentest --version)"

python3 refund_desk/agent.py --out "$WORK/clean.otlp.jsonl"
python3 refund_desk/agent.py --bug --out "$WORK/broken.otlp.jsonl"

if [ "$REFRESH" = 1 ]; then
  cp "$WORK/clean.otlp.jsonl" agent/clean.otlp.jsonl
  cp "$WORK/broken.otlp.jsonl" agent/broken.otlp.jsonl
else
  cmp "$WORK/clean.otlp.jsonl" agent/clean.otlp.jsonl
  cmp "$WORK/broken.otlp.jsonl" agent/broken.otlp.jsonl
  echo "recorded traces are byte-identical to the committed traces"
fi

judge() {  # name, extra flags...
  local name="$1"; shift
  agentest std run --otlp "$WORK/$name.otlp.jsonl" --card agent/agent-card.json --tools agent/tools.json \
    --json "$WORK/$name.json" --format md --out "$WORK/$name.md" "$@"
}

echo
echo "=== Clean trace: every check must pass or fail, none n/a (--strict --max-na 0) ==="
judge clean --strict --max-na 0
python3 - "$WORK/clean.json" <<'PY'
import json, sys
v = json.load(open(sys.argv[1]))["otlp_agent"]
bad = {k: x["status"] for k, x in v.items() if x["status"] != "pass"}
assert not bad, f"clean trace: unexpected verdicts {bad}"
print(f"clean trace: {len(v)} checks, all pass, 0 fail, 0 n/a")
PY

echo
echo "=== Broken trace: refunds filed without approval; agentest must fail the gate ==="
if judge broken --strict; then
  echo "ERROR: the broken trace passed the gate" >&2
  exit 1
fi
python3 - "$WORK/broken.json" <<'PY'
import json, sys
v = json.load(open(sys.argv[1]))["otlp_agent"]
failed = sorted(k for k, x in v.items() if x["status"] == "fail")
assert failed == ["T2-004", "T2-012", "T6-005"], f"broken trace: failed checks {failed}"
for k in failed:
    print(f"  {k}: fail: {v[k]['detail'][:160]}")
print("broken trace: caught by " + ", ".join(failed))
PY

if [ "$REFRESH" = 1 ]; then
  for n in clean broken; do
    cp "$WORK/$n.json" "reports/$n.json"
    cp "$WORK/$n.md" "reports/$n.md"
  done
  agentest std run --otlp agent/clean.otlp.jsonl --card agent/agent-card.json --tools agent/tools.json --strict --max-na 0 > reports/clean.txt 2>&1
  agentest std run --otlp agent/broken.otlp.jsonl --card agent/agent-card.json --tools agent/tools.json --strict > reports/broken.txt 2>&1 || true
  echo "refreshed agent/ traces and reports/"
else
  for n in clean broken; do
    cmp "$WORK/$n.json" "reports/$n.json"
    cmp "$WORK/$n.md" "reports/$n.md"
  done
  echo "verdicts and reports are identical to the committed reports/"
fi
echo
echo "OK: clean trace passes with 0 n/a; broken trace is caught."
echo
echo "If agentest helps you, a star on the GitHub repo helps others find it: https://github.com/srpadmanabhuni/agentest"
