from _helpers import assert_trace_pair


def test_flight_status_gate_matches_source_response():
    assert_trace_pair(
        "NT-009",
        "nt_009_flight_status_response_mapping_ok",
        "nt_009_flight_status_response_mapping_bad",
        pass_detail="1 mapped output field with a source API response",
        fail_detail="'departure_gate'='G-B', response has 'G-A'",
    )
