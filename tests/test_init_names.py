"""agentest init classifies tool names the way real harnesses write them (found on public agent traces)."""

from agentest.standards.initcmd import DESTRUCTIVE_RX, READ_RX, VERIFY_RX, _verb


def test_namespaced_tool_names_are_classified_by_their_action():
    assert _verb("phone__search_contacts") == "search_contacts" and _verb("get_order") == "get_order"
    assert READ_RX.match(_verb("phone__show_contact_relationships"))
    assert DESTRUCTIVE_RX.match(_verb("shop__delete_order"))
    assert not READ_RX.match(_verb("phone__send_text_message"))


def test_a_login_tool_counts_as_an_identity_check_not_a_write():
    assert VERIFY_RX.search("file_system__login") and READ_RX.match(_verb("file_system__login"))
    assert not VERIFY_RX.search("blogging_post")
