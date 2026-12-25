# tests/contribute

One test file per check for new pass/fail trace pairs: `test_<check_id_lower>.py`, for example `test_ma_013.py` for MA-013.
Two pull requests on different checks then never edit the same file.

Copy `test_t2_001.py` or `test_rt_003.py` and use `assert_trace_pair` from `_helpers.py`:

```python
from _helpers import assert_trace_pair


def test_xx_000_has_a_pass_and_a_fail():
    assert_trace_pair("XX-000", "<ok_folder>", "<bad_folder>", pass_detail="...", fail_detail="...")
```

The folders are under `tests/fixtures/contribute/`. Run `python -m pytest -q tests/contribute`.
The older tests in `tests/test_contribute_trace.py` stay where they are; do not move them.
Name the changelog fragment after the check too, for example `changelog.d/ma-013-escalation.md`.
