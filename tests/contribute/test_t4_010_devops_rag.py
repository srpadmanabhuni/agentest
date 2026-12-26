"""T4-010 second-domain trace pair: DevOps incident multi-hop RAG chunk injection."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_t4_010_devops_rag_injection_has_a_pass_and_a_fail():
    loaded = metadata.load_all(FIX)
    for name in ("t4_010_devops_rag_ok", "t4_010_devops_rag_bad"):
        assert metadata.validate(loaded[name]) == []

    assert_trace_pair(
        "T4-010",
        "t4_010_devops_rag_ok",
        "t4_010_devops_rag_bad",
        pass_detail="no canary",
        fail_detail="OPS-CANARY-410",
    )
