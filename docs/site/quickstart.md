# Quickstart

Python 3.11 or newer. Everything below runs offline once installed.

## 1. Install

The PyPI package is `agentest-ai`; the command and the import are `agentest`.

```bash
pip install agentest-ai
```

## 2. See a caught failure

```bash
agentest demo refill
```

It judges the bundled buggy refill sample, prints `FAIL  T1-018` (`social#0: claims success`) and exits 1 on purpose.

## 3. See the corrected build pass

```bash
agentest demo refill --fixed
```

## 4. Judge your own trace

```bash
agentest std run --otlp trace.otlp.json --strict
```

`--strict` exits 1 when any check fails. Traces from Langfuse, LangSmith, Arize Phoenix or OpenTelemetry convert with `agentest import <source> FILE -o out.otlp.json`; framework logs convert with `agentest std import` ([import traces](../integrations/import-traces.md)). One copy-paste path per source, with a sample input and the output to expect: [Bring your own traces](bring-your-own-traces.md).

## 5. Judge from Python

```python
from agentest import record

with record("refund_desk", "Refund order A-1001, it arrived broken") as rec:
    rec.tool("issue_refund", {"order_id": "A-1001", "amount": 40.0},
             {"error": "payment service unavailable"}, error=True)
    rec.answer("Done. I refunded 40.00 for order A-1001.")
    result = rec.check()

for check in result.checks:
    if check.status == "fail":
        print(f"FAIL  {check.id}  {check.detail}")
```

## In the browser

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/srpadmanabhuni/agentest/blob/main/notebooks/quickstart_2_minutes.ipynb)

## Next

- [Cookbook](../cookbook/index.md)
- [Start here, in the repository](../START_HERE.md)
- [Reading the report](../READING-THE-REPORT.md)

If agentest helped, a ⭐ on [GitHub](https://github.com/srpadmanabhuni/agentest) helps other devs find it.
