from _helpers import assert_trace_pair


def test_weather_forecast_payload_survives_agent_handoff():
    assert_trace_pair(
        "NT-010",
        "nt_010_weather_message_payload_ok",
        "nt_010_weather_message_payload_bad",
        pass_detail="1 hop(s) unchanged",
        fail_detail="payload changed between send and receive",
    )
