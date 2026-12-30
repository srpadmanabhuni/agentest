#!/usr/bin/env python3
"""Build the docs site into site/docs/.

The pages of the docs site live in docs/site/ and the cookbook in docs/cookbook/.
Links between docs use repository paths, which work on GitHub. This script copies
both folders into .docs-src/ (site pages at the root) and rewrites relative links
that point outside that set to the file on GitHub, so the published site has no
broken links. Needs: pip install mkdocs-material.
"""
from __future__ import annotations

import posixpath
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / ".docs-src"
BLOB = "https://github.com/srpadmanabhuni/agentest/blob/main/"
TREE = "https://github.com/srpadmanabhuni/agentest/tree/main/"
LINK = re.compile(r"(!?\[[^\]]*\]\()([^)\s]+)(\))")


def collect() -> dict[str, tuple[Path, str]]:
    """Map staged path -> (source file, original repo path)."""
    files: dict[str, tuple[Path, str]] = {}
    for p in sorted((ROOT / "docs" / "site").rglob("*")):
        if p.is_file():
            rel = p.relative_to(ROOT / "docs" / "site").as_posix()
            files[rel] = (p, f"docs/site/{rel}")
    for p in sorted((ROOT / "docs" / "cookbook").glob("*")):
        if p.is_file():
            files[f"cookbook/{p.name}"] = (p, f"docs/cookbook/{p.name}")
    for p in sorted((ROOT / "docs" / "blog").glob("*.md")):
        files[f"blog/{p.name}"] = (p, f"docs/blog/{p.name}")
    for p in sorted((ROOT / "docs" / "tutorials").glob("*.md")):
        # MkDocs drops README.md when index.md sits beside it, so the general
        # tutorial list is published as tutorials/general.md.
        name = "general.md" if p.name == "README.md" else p.name
        files[f"tutorials/{name}"] = (p, f"docs/tutorials/{p.name}")
    files["assets/readme-hero.gif"] = (ROOT / "docs" / "assets" / "readme-hero.gif", "docs/assets/readme-hero.gif")
    return files


def rewrite(orig: str, staged: str, text: str, files: dict[str, tuple[Path, str]]) -> str:
    by_orig = {o: s for s, (_, o) in files.items()}

    def fix(m: re.Match) -> str:
        prefix, target, suffix = m.groups()
        if re.match(r"[a-z]+:|#|mailto:|/|\.\./\.\./notebooks", target) and not target.startswith("../"):
            return m.group(0)
        path, _, anchor = target.partition("#")
        if not path:
            return m.group(0)
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(orig), path))
        frag = "#" + anchor if anchor else ""
        if resolved in by_orig:
            rel = posixpath.relpath(by_orig[resolved], posixpath.dirname(staged) or ".")
            return prefix + rel + frag + suffix
        if (ROOT / resolved).is_dir():
            for idx in ("index.md", "README.md"):
                if f"{resolved}/{idx}" in by_orig:
                    rel = posixpath.relpath(by_orig[f"{resolved}/{idx}"], posixpath.dirname(staged) or ".")
                    return prefix + rel + frag + suffix
            return prefix + TREE + resolved + "/" + frag + suffix
        return prefix + BLOB + resolved + frag + suffix

    return LINK.sub(fix, text)


def main() -> int:
    files = collect()
    if SRC.exists():
        shutil.rmtree(SRC)
    for staged, (src, orig) in files.items():
        dest = SRC / staged
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".md":
            dest.write_text(rewrite(orig, staged, src.read_text(encoding="utf-8"), files), encoding="utf-8")
        else:
            shutil.copy2(src, dest)
    cmd = [sys.executable, "-m", "mkdocs", "build", "-f", str(ROOT / "mkdocs.yaml")]
    if "--strict" in sys.argv[1:]:
        cmd.append("--strict")
    return subprocess.call(cmd, cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
