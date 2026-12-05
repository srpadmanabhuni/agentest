#!/usr/bin/env python3
"""Offline documentation relative-link checker (stdlib only).

Walks Markdown documentation files in the repository and checks that relative
file, directory, and local image links resolve on disk. External URLs and
anchor-only links (#section) are ignored without making network requests.

Usage:
  python scripts/check_doc_links.py
  python scripts/check_doc_links.py docs/tutorials docs/walkthroughs
  python scripts/check_doc_links.py --root path/to/repo docs/tutorials
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Iterator, Sequence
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


def iter_markdown_files(directory: Path, root: Path) -> Iterator[Path]:
    """Yield documentation Markdown files under directory without following external symlinks."""
    for dirpath, dirnames, filenames in os.walk(directory, followlinks=False):
        current = Path(dirpath)
        is_top = current == root
        kept_dirs: list[str] = []
        for name in sorted(dirnames):
            if name.startswith(".") or name in SKIP_DIRS or (is_top and name in SKIP_TOP):
                continue
            sub = current / name
            if sub.is_symlink() and not sub.resolve().is_relative_to(root):
                continue
            kept_dirs.append(name)
        dirnames[:] = kept_dirs
        for name in sorted(filenames):
            if name.endswith(".md") and not name.startswith("."):
                candidate = current / name
                if candidate.is_symlink() and not candidate.resolve().is_relative_to(root):
                    continue
                yield candidate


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


def _resolve_scan_dirs(root: Path, dirs: Sequence[Path] | None) -> tuple[list[Path], list[str]]:
    """Validate target directories, prune overlaps, and reject symlink escapes."""
    if not dirs:
        return [root], []

    resolved_dirs: list[Path] = []
    errors: list[str] = []
    for raw in dirs:
        candidate = raw if raw.is_absolute() else (root / raw)
        if not candidate.exists():
            errors.append(f"ERROR: directory does not exist: {raw}")
            continue
        if not candidate.is_dir():
            errors.append(f"ERROR: path is not a directory: {raw}")
            continue
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root):
            errors.append(f"ERROR: directory escapes root '{root}': {raw}")
            continue
        resolved_dirs.append(resolved)

    unique_dirs: list[Path] = []
    for d in sorted(set(resolved_dirs)):
        if not any(d != parent and d.is_relative_to(parent) for parent in unique_dirs):
            unique_dirs.append(d)
    return unique_dirs, errors


def check_doc_links(root: Path = ROOT, dirs: Sequence[Path] | None = None) -> tuple[int, list[LinkError]]:
    """Check relative Markdown links in ``dirs`` (or ``root`` when omitted)."""
    resolved_root = root.resolve()
    scan_dirs, dir_errors = _resolve_scan_dirs(resolved_root, dirs)
    if dir_errors:
        return 0, [LinkError(resolved_root, 0, str(dirs), msg) for msg in dir_errors]

    cache: dict[Path, set[str]] = {}
    errors: list[LinkError] = []
    seen_files: set[Path] = set()

    for scan_dir in scan_dirs:
        for md_file in iter_markdown_files(scan_dir, resolved_root):
            real_file = md_file.resolve()
            if real_file in seen_files:
                continue
            seen_files.add(real_file)
            try:
                text = md_file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(LinkError(md_file, 1, "<file>", f"could not read file: {exc}"))
                continue
            for line, raw, is_image, unclosed in extract_links(text):
                err = _validate_link(md_file, line, raw, is_image, unclosed, resolved_root, cache)
                if err is not None:
                    errors.append(err)

    return len(seen_files), errors


def _resolve_cli_inputs(raw_root: Path | None, raw_dirs: Sequence[Path]) -> tuple[Path | None, list[Path], list[str]]:
    """Resolve CLI ``--root`` and positional directory arguments cleanly."""
    if raw_root is not None:
        if not raw_root.exists() or not raw_root.is_dir():
            return None, [], [f"ERROR: invalid --root directory: {raw_root}"]
        return raw_root.resolve(), list(raw_dirs), []

    if not raw_dirs:
        return ROOT, [], []

    link_paths: list[Path] = []
    errors: list[str] = []
    for d in raw_dirs:
        raw = d if d.is_absolute() else ((Path.cwd() / d) if (Path.cwd() / d).exists() else (ROOT / d))
        if not raw.exists():
            errors.append(f"ERROR: directory does not exist: {d}")
        elif not raw.is_dir():
            errors.append(f"ERROR: path is not a directory: {d}")
        else:
            # Resolve parent dirs (e.g. /var -> /private/var) while keeping a final symlink detectable.
            link_paths.append(raw.parent.resolve() / raw.name)
    if errors:
        return None, [], errors

    if all(p.is_relative_to(ROOT) for p in link_paths):
        return ROOT, link_paths, []
    try:
        common = Path(os.path.commonpath([str(p) for p in link_paths]))
    except ValueError:
        return None, [], ["ERROR: directories do not share a common root; pass --root explicitly"]
    return common, link_paths, []


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; returns 0 when all checked links are valid."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dirs", nargs="*", type=Path, help="Directories to scan (defaults to repository root)")
    parser.add_argument("--root", type=Path, default=None, help="Base root for resolving '/' links and checking bounds")
    args = parser.parse_args(argv)

    root, dirs, cli_errors = _resolve_cli_inputs(args.root, args.dirs)
    if cli_errors or root is None:
        for msg in cli_errors:
            print(msg, file=sys.stderr)
        return 1

    scan_dirs, dir_errors = _resolve_scan_dirs(root, dirs or None)
    if dir_errors:
        for msg in dir_errors:
            print(msg, file=sys.stderr)
        return 1

    files_checked, errors = check_doc_links(root, scan_dirs if dirs else None)
    for err in errors:
        print(err.format(root), file=sys.stderr)

    status = "FAILED" if errors else "passed"
    print(f"doc link check {status} ({files_checked} files checked, {len(errors)} issue(s))")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
