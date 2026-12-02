#!/usr/bin/env python3
"""Offline documentation relative-link checker (stdlib only).

Walks Markdown documentation files in the repository and checks that relative
file, directory, and local image links resolve on disk. External URLs and
anchor-only links (#section) are ignored without making network requests.

Usage:
  python scripts/check_doc_links.py
  python scripts/check_doc_links.py --root path/to/repo
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SKIP_TOP = frozenset({"fixtures"})
SKIP_DIRS = frozenset({".venv", "venv", "build", "dist", "node_modules", "__pycache__"})
INDEX_FILES = ("README.md", "readme.md", "index.md", "INDEX.md", "index.html")

NON_PROSE_RE = re.compile(r"```[\s\S]*?```|~~~[\s\S]*?~~~|<!--[\s\S]*?-->|`[^`\n]*`")
INLINE_LINK_RE = re.compile(r"(!?)\[(?:[^\[\]\n]|\[[^\]\n]*\](?:\([^)\n]*\))?)*\]\(")
REF_DEF_RE = re.compile(r"^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*(\S.*)$", re.MULTILINE)
HTML_LINK_RE = re.compile(
    r"""<(a)\b[^>]*\bhref\s*=\s*(?:"([^"]*)"|'([^']*)')|<(img)\b[^>]*\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.IGNORECASE,
)
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
TITLE_RE = re.compile(r'^(.*?)\s+(?:"[^"]*"|\'[^\']*\')\s*$')


@dataclass(frozen=True)
class LinkError:
    """A broken or malformed relative link."""

    source: Path
    line: int
    target: str
    reason: str
    resolved: Path | None = None

    def format(self, root: Path) -> str:
        rel_src = self.source.relative_to(root).as_posix() if self.source.is_relative_to(root) else str(self.source)
        detail = self.reason
        if self.resolved is not None:
            rel_dst = self.resolved.relative_to(root).as_posix() if self.resolved.is_relative_to(root) else str(self.resolved)
            detail = f"{detail}; resolved to '{rel_dst}'"
        return f"ERROR {rel_src}:{self.line}: broken link {self.target!r} ({detail})"


def _closing_paren(text: str, start: int) -> tuple[str, bool]:
    """Read inside `(...)` up to the matching `)` on the same line."""
    depth, in_angle, end = 1, False, start
    line_end = text.find("\n", start)
    limit = len(text) if line_end == -1 else line_end
    while end < limit:
        ch = text[end]
        if ch == "\\" and end + 1 < limit:
            end += 2
            continue
        if ch == "<" and not text[start:end].strip() and ">" in text[end:limit]:
            in_angle = True
        elif ch == ">" and in_angle:
            in_angle = False
        elif not in_angle:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return text[start:end], True
        end += 1
    return text[start:end], False


def extract_links(markdown_text: str) -> list[tuple[int, str, bool, bool]]:
    """Return ``(line, raw_target, is_image, unclosed)`` items from Markdown text."""
    # Replace code blocks/comments with matching newlines so line numbers stay accurate.
    cleaned = NON_PROSE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), markdown_text)
    found: list[tuple[int, str, bool, bool]] = []

    for m in INLINE_LINK_RE.finditer(cleaned):
        raw, closed = _closing_paren(cleaned, m.end())
        found.append((cleaned.count("\n", 0, m.start()) + 1, raw, bool(m.group(1)), not closed))

    for m in REF_DEF_RE.finditer(cleaned):
        found.append((cleaned.count("\n", 0, m.start()) + 1, m.group(1), False, False))

    for m in HTML_LINK_RE.finditer(cleaned):
        is_image = m.group(4) is not None
        target = next((g for g in m.groups()[1:] if g is not None and g not in ("a", "img")), "")
        found.append((cleaned.count("\n", 0, m.start()) + 1, target, is_image, False))

    return sorted(found, key=lambda item: item[0])


def iter_markdown_files(root: Path) -> Iterator[Path]:
    """Yield documentation Markdown files under root in sorted order."""
    for dirpath, dirnames, filenames in os.walk(root):
        is_top = Path(dirpath) == root
        dirnames[:] = sorted(
            d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS and not (is_top and d in SKIP_TOP)
        )
        for name in sorted(filenames):
            if name.endswith(".md") and not name.startswith("."):
                yield Path(dirpath) / name


def _parse_target(raw: str) -> tuple[str | None, str | None]:
    stripped = raw.strip()
    if not stripped:
        return None, "empty link target"
    if stripped.startswith("<"):
        end = stripped.find(">", 1)
        if end == -1:
            return None, "malformed link target (unclosed '<')"
        inner = stripped[1:end].strip()
        return (inner, None) if inner else (None, "empty link target")
    m = TITLE_RE.match(stripped)
    dest = (m.group(1) if m else stripped).strip()
    if not dest:
        return None, "empty link target"
    if "<" in dest or ">" in dest:
        return None, "malformed link target"
    return dest, None


def _exact_case_exists(root: Path, target: Path, cache: dict[Path, set[str]]) -> bool:
    if not target.exists() or not target.is_relative_to(root):
        return False
    cur = root
    for part in target.relative_to(root).parts:
        entries = cache.get(cur)
        if entries is None:
            try:
                entries = {e.name for e in cur.iterdir()}
            except OSError:
                return False
            cache[cur] = entries
        if part not in entries:
            return False
        cur = cur / part
    return True


def _validate_link(
    source: Path, line: int, raw: str, is_image: bool, unclosed: bool, root: Path, cache: dict[Path, set[str]]
) -> LinkError | None:
    if unclosed:
        return LinkError(source, line, raw.strip(), "malformed link target (unclosed ')')")

    dest, err = _parse_target(raw)
    if err or dest is None:
        return LinkError(source, line, raw.strip(), err or "invalid link target")
    if dest.startswith("//") or SCHEME_RE.match(dest):
        return None
    if dest.startswith("#"):
        return LinkError(source, line, dest, "empty anchor link") if dest == "#" else None

    parts = urlsplit(dest)
    if not parts.path:
        return LinkError(source, line, dest, "missing path before query string")

    decoded = unquote(parts.path)
    candidate = (root / decoded.lstrip("/")) if decoded.startswith("/") else (source.parent / decoded)
    resolved = Path(os.path.normpath(str(candidate)))

    if not resolved.is_relative_to(root):
        return LinkError(source, line, dest, "target escapes repository root", resolved)
    if not _exact_case_exists(root, resolved, cache):
        reason = "target path case mismatch" if resolved.exists() else (
            "target directory does not exist" if decoded.endswith("/") else "target path does not exist"
        )
        return LinkError(source, line, dest, reason, resolved)

    if is_image:
        if decoded.endswith("/") or resolved.is_dir():
            return LinkError(source, line, dest, "image link points to a directory, expected a file", resolved)
        return None if resolved.is_file() else LinkError(source, line, dest, "image target is not a regular file", resolved)
    if decoded.endswith("/") and not resolved.is_dir():
        return LinkError(source, line, dest, "link ends with '/' but target is not a directory", resolved)
    if resolved.is_dir():
        if parts.fragment and not any((resolved / idx).is_file() for idx in INDEX_FILES):
            return LinkError(source, line, dest, "directory link has fragment but directory has no index file", resolved)
        return None
    return None if resolved.is_file() else LinkError(source, line, dest, "target is neither a file nor a directory", resolved)


def check_doc_links(root: Path = ROOT) -> tuple[int, list[LinkError]]:
    """Check all relative Markdown links under root; return ``(files_checked, errors)``."""
    resolved_root = root.resolve()
    cache: dict[Path, set[str]] = {}
    errors: list[LinkError] = []
    files_checked = 0

    for md_file in iter_markdown_files(resolved_root):
        files_checked += 1
        try:
            text = md_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(LinkError(md_file, 1, "<file>", f"could not read file: {exc}"))
            continue
        for line, raw, is_image, unclosed in extract_links(text):
            err = _validate_link(md_file, line, raw, is_image, unclosed, resolved_root, cache)
            if err is not None:
                errors.append(err)

    return files_checked, errors


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; returns 0 when all checked links are valid."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root directory to scan")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    files_checked, errors = check_doc_links(root)
    for err in errors:
        print(err.format(root), file=sys.stderr)

    status = "FAILED" if errors else "passed"
    print(f"doc link check {status} ({files_checked} files checked, {len(errors)} issue(s))")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
