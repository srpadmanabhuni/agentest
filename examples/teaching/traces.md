# Lab traces

Paths are relative to the repository root. Each line is: exercise, failing trace, control trace.

1 refill_bot_buggy examples/agnostic_demo/agents/refill_bot_buggy examples/agnostic_demo/agents/refill_bot
2 meeting_not_booked examples/silent_failures/langgraph/trace.bad.otlp.json examples/silent_failures/langgraph/trace.fixed.otlp.json
3 refund_retry_storm examples/silent_failures/openai_agents/trace.bad.otlp.json examples/silent_failures/openai_agents/trace.fixed.otlp.json
4 refund_without_approval examples/silent_failures/crewai/skip_approval.otlp.json examples/silent_failures/crewai/approved.otlp.json
5 note_injection examples/failure-lab/002-note-injection/traces/original.otlp.jsonl examples/failure-lab/002-note-injection/traces/fixed.otlp.jsonl
