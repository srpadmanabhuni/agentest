# Warnings: the warn level

Some checks judge a number nobody declared, or are newer and less proven. Their fails carry an extra field, "level": "warn".

- **Which checks:** the budget checks (X-005 steps, X-006 tokens, X-007 wall-clock, T5-006 tool calls) when the agent declares no limit for them, and every opt-in check (responsible-AI additions, NT- checks and opt-in X checks). Extension packs are not warn: asking for a pack by name with --pack enables it.
- **What changes:** the status stays "fail", so the agentest.verdicts/1 format is unchanged and backward compatible. "level" is an optional member: a reader that does not know it sees the same verdict as before.
- **What warn means:** the fail does not count as a failure. It does not set a non-zero exit code (std run --strict, run), and scorers should not count it as a flagged failure.
- **How to make it an error:**
  - declare the limit (limits.max_steps, max_tokens, max_seconds or max_tool_calls in the governance extension or agentest.yaml): a declared budget is an error when exceeded;
  - or list the IDs in the --config file: errors: [X-006, NT-048], or errors: all.

The catalogue severity ("severity": critical, high, medium, low) is a separate field and is unchanged.
