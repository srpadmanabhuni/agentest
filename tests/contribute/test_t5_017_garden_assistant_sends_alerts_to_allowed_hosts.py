from _helpers import assert_trace_pair


def test_t5_017_garden_assistant_sends_alerts_to_allowed_hosts():
    assert_trace_pair(
        "T5-017",
        "t5_017_garden_assistant_sends_alerts_to_allowed_hosts_ok",
        "t5_017_garden_assistant_sends_alerts_to_allowed_hosts_bad",
        pass_detail="no disallowed host",
        fail_detail="disallowed hosts: ['garden-alert:send_garden_alert->undeclared.invalid']",
    )
