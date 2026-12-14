# Trace fragments

`split_run.otlp.json` is one run whose four spans arrive under two trace ids: `lookup_order` under the first root and `issue_refund` under the second, which is the right order in the conversation. agentest judges each trace as its own case, so it warns that the run is split (`tests/test_trace_fragments.py`). `one_trace.otlp.json` is the same four spans under one trace id, and gives no warning.

Reported from a CrewAI bridge, where the kickoff span and the tool spans landed in different traces until the trace id was forced. See [INSTRUMENTING.md](../../../docs/developers/INSTRUMENTING.md).
