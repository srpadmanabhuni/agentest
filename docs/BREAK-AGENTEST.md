# Break agentest (24-hour challenge, 9 Dec 2026)

Submit a recorded agent trace that should fail a check but passes.

## How to enter

Install agentest:

```bash
pip install agentest-ai
```

Run it on your recorded trace. Swap in your file and, if you have them, `--tools` and `--card`:

```bash
agentest std run --otlp your_trace.otlp.json --format md
```

If a check should have failed but the verdict was `pass` (or `n/a` when the signal was in the trace), open a [Break agentest: missed failure](https://github.com/srpadmanabhuni/agentest/issues/new?template=break-agentest-missed-failure.yml) issue. Redact secrets and personal data before you paste or attach the trace.

## Rules

- Submit a trace that should fail but passes, using the [issue template](https://github.com/srpadmanabhuni/agentest/issues/new?template=break-agentest-missed-failure.yml).
- Maintainers reproduce it. A confirmed case is added as a test fixture, and the submitter is credited by handle in the next release notes and [CONTRIBUTORS.md](../CONTRIBUTORS.md).
- Credit only: no prizes, and nothing tied to upvotes, stars or votes.
- The 24-hour window is 00:00–24:00 Pacific Time on 9 December 2026 (13:30 IST on 9 December through 13:30 IST on 10 December).
- Redact secrets. Do not paste API keys, tokens, customer data, or personal data.
- Cases found after the window are still welcome as normal issues, for example a [false negative (missed defect)](https://github.com/srpadmanabhuni/agentest/issues/new?template=false-negative.yml).

## Enhance and contribute

Want to help beyond the challenge? See [CONTRIBUTING.md](../CONTRIBUTING.md).
