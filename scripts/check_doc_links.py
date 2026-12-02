"""Offline relative-link checker for Markdown documentation directories."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
_INLINE_CODE_RE = re.compile(r"`[^`]*`")
_SKIP_PREFIXES = ("http://", "https://", "mailto:", "tel:", "data:", "#")


def check_file(md_file: Path) -> list[tuple[int, str]]:
    """Return a list of (line_number, raw_target) for broken relative links."""
    broken: list[tuple[int, str]] = []
    in_fence = False
    for lineno, line in enumerate(md_file.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        cleaned = _INLINE_CODE_RE.sub("", line)
        for match in _LINK_RE.finditer(cleaned):
            raw = match.group(1).strip()
            if not raw:
                continue
            target = raw.split()[0].strip("<>")
            if not target or target.startswith(_SKIP_PREFIXES):
                continue
            path_part = target.split("#", 1)[0].split("?", 1)[0]
            if not path_part:
                continue
            resolved = (md_file.parent / unquote(path_part)).resolve()
            if not resolved.exists():
                broken.append((lineno, raw))
    return broken


def check_paths(paths: list[Path]) -> list[str]:
    """Return formatted file:line error messages for all broken relative links."""
    errors: list[str] = []
    for base in paths:
        md_files = [base] if base.is_file() else sorted(base.rglob("*.md"))
        for md_file in md_files:
            for lineno, raw in check_file(md_file):
                errors.append(f"{md_file}:{lineno}: broken relative link: {raw}")
    return errors


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("usage: check_doc_links.py <path> [<path> ...]", file=sys.stderr)
        return 2
    errors = check_paths([Path(a) for a in args])
    for err in errors:
        print(err)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
