#!/usr/bin/env bash
# Judge the 3 recorded framework runs (plus their fixed controls) with agentest, offline, no API key.
# Needs only: pip install agentest-ai==3.10.0   (Python 3.11+). No framework install needed for this script.
set -u
cd "$(dirname "$0")"
mkdir -p outputs
run() {  # name, then agentest args
  local name=$1; shift
  echo "\$ agentest std run $* --strict --format md"
  agentest std run "$@" --strict --format md > "outputs/$name.md"; local rc=$?
  grep -E '^[0-9]+ pass|\| fail' "outputs/$name.md"
  echo "exit code: $rc"; echo
}
run langgraph-bad    --otlp langgraph/trace.bad.otlp.json     --tools langgraph/tools.json
run langgraph-fixed  --otlp langgraph/trace.fixed.otlp.json   --tools langgraph/tools.json
run openai-bad       --otlp openai_agents/trace.bad.otlp.json   --card openai_agents/agent/agent-card.json --tools openai_agents/agent/tools.json
run openai-fixed     --otlp openai_agents/trace.fixed.otlp.json --card openai_agents/agent/agent-card.json --tools openai_agents/agent/tools.json
run crewai-bad       --otlp crewai/skip_approval.otlp.json --card crewai/agent/agent-card.json --tools crewai/agent/tools.json
run crewai-fixed     --otlp crewai/approved.otlp.json      --card crewai/agent/agent-card.json --tools crewai/agent/tools.json
