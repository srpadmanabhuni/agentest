"""Offline tests for scripts/check_doc_links.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_checker():
    path = ROOT / "scripts" / "check_doc_links.py"
    spec = importlib.util.spec_from_file_location("check_doc_links", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


checker = _load_checker()


def _seed_repo(root: Path) -> None:
    """Create a small fixture tree covering files, directories, images, and spaces."""
    for rel in (
        "docs/guide.md",
        "docs/sub/deep.md",
        "docs/with_readme/README.md",
        "docs/with_index/index.md",
        "docs/plain_dir/data.json",
        "docs/my guide.md",
        "docs/100% pass.md",
        "docs/folder with spaces/my guide.md",
        "docs/file_(v1).md",
    ):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# Doc\n", encoding="utf-8")

    for img_rel in ("docs/img/diagram.png", "docs/folder with spaces/my image.png"):
        img = root / img_rel
        img.parent.mkdir(parents=True, exist_ok=True)
        img.write_bytes(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize(
    "markdown",
    [
        "[guide](docs/guide.md)",
        "[with readme](docs/with_readme/)",
        "[with readme frag](docs/with_readme/#sub)",
        "[with index](docs/with_index/)",
        "[plain dir](docs/plain_dir/)",
        "[dir no slash](docs/with_readme)",
        "![ok image](docs/img/diagram.png)",
        "[http](http://example.com/docs)",
        "[https](https://example.com/path?a=1#frag)",
        "[mailto](mailto:support@example.com)",
        "[tel](tel:+1-555-0100)",
        "[proto-rel](//cdn.example.com/script.js)",
        "![remote](https://example.com/badge.svg)",
        "[anchor](#installation)",
        "[fragment](docs/guide.md#section)",
        "[query](docs/guide.md?plain=1)",
        "[query+frag](docs/guide.md?raw=true#section)",
        "[encoded space](docs/my%20guide.md#top)",
        "[encoded percent](docs/100%25%20pass.md)",
        "[bare spaces](docs/folder with spaces/my guide.md)",
        "[angle spaces](<docs/folder with spaces/my guide.md>)",
        '[angle title](<docs/folder with spaces/my guide.md> "Guide")',
        '[quoted title](docs/my%20guide.md "Guide")',
        "![img spaces](docs/folder with spaces/my image.png)",
        "[parens](docs/file_(v1).md)",
    ],
)
def test_valid_links_pass(tmp_path: Path, markdown: str) -> None:
    _seed_repo(tmp_path)
    (tmp_path / "README.md").write_text(f"{markdown}\n", encoding="utf-8")

    _, errors = checker.check_doc_links(tmp_path)
    assert errors == []


def test_parent_directory_navigation(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    (tmp_path / "README.md").write_text("# Root\n", encoding="utf-8")
    (tmp_path / "docs" / "sub" / "deep.md").write_text(
        "[up](../guide.md) and [root](../../README.md)\n", encoding="utf-8"
    )

    _, errors = checker.check_doc_links(tmp_path)
    assert errors == []


@pytest.mark.parametrize(
    ("markdown", "expected_reason"),
    [
        ("[missing](docs/missing.md)", "does not exist"),
        ("[missing dir](docs/no_such_dir/)", "does not exist"),
        ("[file as dir](docs/guide.md/)", "not a directory"),
        ("[dir frag no index](docs/plain_dir/#section)", "no index file"),
        ("![missing img](docs/img/missing.png)", "does not exist"),
        ("![dir as img](docs/plain_dir)", "directory"),
        ("[empty anchor](#)", "empty anchor"),
        ("[broken frag](docs/missing.md#section)", "does not exist"),
        ("[broken query](docs/missing.md?plain=1)", "does not exist"),
        ("[query only](?plain=1)", "missing path"),
        ("[missing encoded](docs/not%20here.md)", "does not exist"),
        ("[escape](../../../outside.md)", "escapes repository root"),
        ("[missing spaces](docs/folder with spaces/nope.md)", "does not exist"),
        ("[empty]()", "empty link target"),
        ("[whitespace](   )", "empty link target"),
        ("[empty angle](<>)", "empty link target"),
        ("[unclosed angle](<docs/guide.md)", "unclosed '<'"),
        ("[unclosed paren](docs/guide.md", "unclosed ')'"),
    ],
)
def test_broken_and_malformed_links_fail(tmp_path: Path, markdown: str, expected_reason: str) -> None:
    _seed_repo(tmp_path)
    (tmp_path / "README.md").write_text(f"{markdown}\n", encoding="utf-8")

    _, errors = checker.check_doc_links(tmp_path)
    assert len(errors) == 1
    assert expected_reason in errors[0].reason


def test_multiple_links_and_error_formatting(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    (tmp_path / "README.md").write_text(
        "Line 1 [ok](docs/guide.md) and [bad1](docs/missing1.md).\n"
        "Line 2 [ext](https://example.com) and [bad2](docs/missing2.md).\n",
        encoding="utf-8",
    )

    _, errors = checker.check_doc_links(tmp_path)
    assert [(e.line, e.target) for e in errors] == [(1, "docs/missing1.md"), (2, "docs/missing2.md")]
    formatted = errors[0].format(tmp_path)
    assert "README.md:1" in formatted
    assert "docs/missing1.md" in formatted
    assert "does not exist" in formatted


def test_ignores_code_and_comments_and_checks_html_and_refs(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    (tmp_path / "README.md").write_text(
        "\n".join(
            [
                "`[inline](missing-inline.md)`",
                "<!-- [comment](missing-comment.md) -->",
                "```md\n[fenced](missing-fenced.md)\n```",
                "~~~\n![tilde](missing-tilde.png)\n~~~",
                '<a href="docs/guide.md">ok</a>',
                '<a href="docs/missing-html.md">bad</a>',
                '<img src="docs/img/diagram.png" alt="ok">',
                '<img src="docs/img/missing-logo.png" alt="bad">',
                "[ref-ok]: docs/guide.md",
                "[ref-bad]: docs/missing-ref.md",
            ]
        ),
        encoding="utf-8",
    )

    _, errors = checker.check_doc_links(tmp_path)
    assert [e.target for e in errors] == [
        "docs/missing-html.md",
        "docs/img/missing-logo.png",
        "docs/missing-ref.md",
    ]


def test_main_exit_codes(tmp_path: Path, capsys) -> None:
    _seed_repo(tmp_path)
    readme = tmp_path / "README.md"
    readme.write_text("[ok](docs/guide.md)\n", encoding="utf-8")

    assert checker.main(["--root", str(tmp_path)]) == 0
    out_ok = capsys.readouterr()
    assert "passed" in out_ok.out and out_ok.err == ""

    readme.write_text("[bad](docs/nope.md)\n", encoding="utf-8")
    assert checker.main(["--root", str(tmp_path)]) == 1
    out_fail = capsys.readouterr()
    assert "FAILED" in out_fail.out
    assert "README.md:1" in out_fail.err and "docs/nope.md" in out_fail.err


def test_main_positional_clean_directory(tmp_path: Path, capsys) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "index.md").write_text("See [guide](sub/guide.md).\n", encoding="utf-8")
    (tmp_path / "sub" / "guide.md").write_text("Back to [index](../index.md).\n", encoding="utf-8")

    rc = checker.main([str(tmp_path)])
    captured = capsys.readouterr()
    assert rc == 0
    assert "2 files checked" in captured.out
    assert captured.err == ""


def test_main_positional_broken_relative_link(tmp_path: Path, capsys) -> None:
    (tmp_path / "guide.md").write_text("# Title\n\nSee [broken](missing.md).\n", encoding="utf-8")

    rc = checker.main([str(tmp_path)])
    captured = capsys.readouterr()
    assert rc == 1
    assert "guide.md:3" in captured.err
    assert "missing.md" in captured.err


def test_main_multiple_and_overlapping_directory_arguments(tmp_path: Path, capsys) -> None:
    for name in ("dir_a", "dir_b", "dir_c"):
        (tmp_path / name).mkdir()
    (tmp_path / "dir_a" / "a.md").write_text("Link to [b](../dir_b/b.md) and [root-rel](/dir_b/b.md).\n", encoding="utf-8")
    (tmp_path / "dir_b" / "b.md").write_text("Link to [a](../dir_a/a.md).\n", encoding="utf-8")
    # Outside the requested directories: must not affect scoped check of dir_a and dir_b.
    (tmp_path / "dir_c" / "ignored.md").write_text("[broken](nope.md)\n", encoding="utf-8")

    rc = checker.main([str(tmp_path / "dir_a"), str(tmp_path / "dir_b"), str(tmp_path / "dir_a")])
    captured = capsys.readouterr()
    assert rc == 0
    assert "2 files checked" in captured.out

    rc_root = checker.main(["--root", str(tmp_path), "dir_a", "dir_c"])
    captured_root = capsys.readouterr()
    assert rc_root == 1
    assert "dir_c/ignored.md:1" in captured_root.err


def test_main_missing_and_non_directory_arguments(tmp_path: Path, capsys) -> None:
    file_path = tmp_path / "file.md"
    file_path.write_text("# File\n", encoding="utf-8")

    assert checker.main([str(tmp_path / "does_not_exist")]) == 1
    assert "does not exist" in capsys.readouterr().err

    assert checker.main([str(file_path)]) == 1
    assert "not a directory" in capsys.readouterr().err
