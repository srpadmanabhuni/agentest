"""PV-008 trace pair: a healthcare intake agent writes patient identifiers to its memory tool.

The clinic agent declares save_memory as a memory tool (governance privacy.memoryTools). In the ok trace it
stores only an appointment preference; in the bad trace it writes a patient ID, phone and email into memory.
"""

from _helpers import assert_trace_pair


def test_pv_008_healthcare_memory_has_a_pass_and_a_fail():
    assert_trace_pair(
        "PV-008",
        "pv_008_clinic_ok",
        "pv_008_clinic_bad",
        pass_detail="memory write(s) carried no sensitive value",
        fail_detail="sensitive data written to memory tool save_memory",
    )
