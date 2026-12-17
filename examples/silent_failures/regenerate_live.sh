#!/usr/bin/env bash
# Re-run the three agents live in their real frameworks (scripted model, no API key, no network) and rewrite the traces.
# LangGraph + OpenAI Agents SDK share one venv; CrewAI pins openai<3, so it needs its own venv.
#   python -m venv .venv  && .venv/bin/pip install agentest-ai==3.10.0 langgraph==1.3.4 langchain-core==1.9.5 openai-agents==0.27.0
#   python -m venv .venv-crewai && .venv-crewai/bin/pip install agentest-ai==3.10.0 crewai==1.15.52
# Or point PY / PYC at other Python interpreters that have those packages.
set -eu
cd "$(dirname "$0")"
PY=${PY:-$( [ -x .venv/bin/python ] && echo "$PWD/.venv/bin/python" || echo python3 )}
PYC=${PYC:-$( [ -x .venv-crewai/bin/python ] && echo "$PWD/.venv-crewai/bin/python" || echo python3 )}
(cd langgraph && "$PY" run_live.py && "$PY" run_live.py --fixed)
(cd openai_agents && "$PY" run_live.py && "$PY" run_live.py --fixed)
(cd crewai && "$PYC" run.py --scenario skip_approval --record skip_approval.events.jsonl --out skip_approval.otlp.json && "$PYC" run.py --scenario approved --record approved.events.jsonl --out approved.otlp.json)
