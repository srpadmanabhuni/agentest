"""NT-056 trace pair: a fictional music assistant calls MCP tools only on declared servers."""

from _helpers import FIX, assert_trace_pair

from agentest.standards import metadata


def test_nt_056_music_assistant_calls_only_declared_mcp_servers():
    cases = ("nt_056_music_mcp_server_ok", "nt_056_music_mcp_server_bad")
    for case in cases:
        assert metadata.validate(metadata.load(FIX / case)) == []

    assert_trace_pair(
        "NT-056",
        *cases,
        pass_detail="2 MCP tool call(s) on declared servers",
        fail_detail="get_album_details called on undeclared MCP server unlisted-music.mcp.example",
    )
