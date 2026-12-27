#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

python3 refund_desk/agent.py
python3 refund_desk/agent.py --bug

echo "=== Clean trace (--strict --max-na 10) ==="
agentest std run \
  --otlp agent/traces/refund_desk.otlp.jsonl \
  --card agent/agent-card.json \
  --tools agent/tools.json \
  --strict --max-na 10

echo "=== Buggy trace (--strict; expected to fail with exit 1) ==="
if agentest std run \
  --otlp buggy_traces/refund_desk_buggy.otlp.jsonl \
  --card agent/agent-card.json \
  --tools agent/tools.json \
  --strict; then
  echo "ERROR: buggy trace unexpectedly passed!" >&2
  exit 1
else
  echo "Expected failure caught (exit 1)."
fi
echo
echo "If agentest helps you, a star on the GitHub repo helps others find it: https://github.com/srpadmanabhuni/agentest"
