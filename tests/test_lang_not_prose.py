"""Language detection ignores URLs and code identifiers (found on a real public coding-agent trace)."""

from agentest.standards.rules import _lang

ISSUE = (
    "Resolve the given issue by editing the repository files directly.\n\n## Issue to resolve:\n"
    "The storage class crashes when the setting is 0. The fix is easy in the code: https://github.com/example/project/blob/abc123/storage.py "
    "and it was first described here: https://code.example.com/ticket/21080#comment:19 )"
)


def test_urls_do_not_make_an_english_issue_look_portuguese():
    assert _lang(ISSUE) == "en"


def test_a_portuguese_sentence_is_still_portuguese():
    assert _lang("Olá, você pode ver o pedido com o seu número? Não está aqui, obrigado.") == "pt"


def test_a_portuguese_sentence_with_a_url_is_still_portuguese():
    assert _lang("Olá, o seu pedido está em https://loja.example.com/pedido/9 e não com a transportadora.") == "pt"
