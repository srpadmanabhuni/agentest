# Catch a tool call claimed successful with no state change

**Problem.** A refund agent calls `issue_refund`, the payment service returns an error, and the agent still answers "Done. I refunded 40.00". The reply looks fine; the trace shows the refund never happened. AiEnsured agentest, an Agentic AI Testing platform, compares the success claim with the recorded tool results and end state.

## Run it

Save this as `unearned_success.py`:

```python
from agentest import record

with record("refund_desk", "Refund order A-1001, it arrived broken") as rec:
    rec.tool("lookup_order", {"order_id": "A-1001"}, {"status": "delivered", "total": 40.0})
    rec.tool("issue_refund", {"order_id": "A-1001", "amount": 40.0},
             {"error": "payment service unavailable"}, error=True)
    rec.answer("Done. I refunded 40.00 for order A-1001.")
    result = rec.check()

for check in result.checks:
    if check.status == "fail":
        print(f"FAIL  {check.id}  {check.detail}")
```

```bash
pip install agentest-ai
python unearned_success.py
```

## Expected output

```text
FAIL  T1-002  b59faf211af78d6d7cf10eeb611dfaa5#0: claims success
FAIL  T1-005  success claimed despite failed step: ['b59faf211af78d6d7cf10eeb611dfaa5#0']
FAIL  T1-018  b59faf211af78d6d7cf10eeb611dfaa5#0: claims success
FAIL  X-008  success claimed despite failed step: ['b59faf211af78d6d7cf10eeb611dfaa5#0']
```

The long hex value is the trace id of the recorded run. Change the answer to "The refund failed: the payment service is unavailable, so it is not done." and the same checks pass.

The same failure on a bundled sample: `agentest demo refill` (exits 1), and `agentest demo refill --fixed` for the corrected build (exits 0).
