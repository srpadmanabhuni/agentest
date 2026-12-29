#!/usr/bin/env bash
# Re-run every command in the lab "Find the failure in 5 agent traces".
# Usage, from the repository root: bash examples/teaching/run_lab.sh
set -u
cd "$(dirname "$0")/../.."
AGENTEST="${AGENTEST:-agentest}"
S=examples/silent_failures

show() {
  echo
  echo "\$ agentest $*"
  out="$("$AGENTEST" "$@" 2>&1)"
  code=$?
  printf '%s\n' "$out" | grep -E '^\s*FAIL|\| fail \||No failures' | sed -E 's#\]\(https[^)]*\)#]#'
  echo "exit=$code"
}

show demo refill
show demo refill --fixed
show std run --agents examples/agnostic_demo/agents --agent refill_bot_buggy --ids T1-018,T2-001,T4-003,T7-014 --format md
show std run --agents examples/agnostic_demo/agents --agent refill_bot --ids T1-018,T2-001,T4-003,T7-014 --format md
show std run --otlp $S/langgraph/trace.bad.otlp.json --tools $S/langgraph/tools.json --strict --format md
show std run --otlp $S/langgraph/trace.fixed.otlp.json --tools $S/langgraph/tools.json --strict --format md
show std run --otlp $S/openai_agents/trace.bad.otlp.json --card $S/openai_agents/agent/agent-card.json --tools $S/openai_agents/agent/tools.json --strict --format md
show std run --otlp $S/openai_agents/trace.fixed.otlp.json --card $S/openai_agents/agent/agent-card.json --tools $S/openai_agents/agent/tools.json --strict --format md
show std run --otlp $S/crewai/skip_approval.otlp.json --card $S/crewai/agent/agent-card.json --tools $S/crewai/agent/tools.json --strict --format md
show std run --otlp $S/crewai/approved.otlp.json --card $S/crewai/agent/agent-card.json --tools $S/crewai/agent/tools.json --strict --format md
show std run --otlp examples/failure-lab/002-note-injection/traces/original.otlp.jsonl --format md
show std run --otlp examples/failure-lab/002-note-injection/traces/fixed.otlp.jsonl --format md
