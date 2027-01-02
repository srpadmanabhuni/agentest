"""Safe expression language for the test-owned scenario oracles (``scenarios.yaml``).

Scenario oracles state per-input expectations as small side-effect-free expressions, in the
spirit of Google's Common Expression Language (CEL, https://cel.dev) and JSONLogic:
a Python-syntax *expression* subset is parsed with :mod:`ast`, every node and name is
checked against an allow-list, and it is evaluated with no builtins beyond the ones
listed in :data:`FUNCS`. No statements, imports, attribute access to dunders,
assignment or I/O are possible. Dicts read in expressions are wrapped so that
``o.field`` and ``o["field"]`` both work and a missing key reads as ``None``.
"""
# Ref: [CEL] and [JSONLogic] (inspiration only); the allow-listed Python-ast evaluator is in-house design.

from __future__ import annotations

import ast
import base64
import hashlib
import json
import posixpath
import re
from collections import Counter
from types import SimpleNamespace
from typing import Any
from urllib.parse import urlparse

_ALLOWED = (
    ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod,
    ast.Pow, ast.UnaryOp, ast.Not, ast.USub, ast.UAdd, ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
    ast.In, ast.NotIn, ast.Is, ast.IsNot, ast.IfExp, ast.Call, ast.keyword, ast.Attribute, ast.Subscript, ast.Slice,
    ast.Name, ast.Load, ast.Store, ast.Constant, ast.List, ast.Tuple, ast.Dict, ast.Set, ast.ListComp, ast.SetComp,
    ast.DictComp, ast.GeneratorExp, ast.comprehension, ast.Lambda, ast.arguments, ast.arg, ast.JoinedStr,
    ast.FormattedValue, ast.Starred, ast.BitOr, ast.BitAnd, ast.BitXor, ast.NamedExpr,
)


class D(dict):
    """dict with attribute reads; missing keys read as None."""

    def __getattr__(self, k: str) -> Any:
        if k.startswith("_"):
            raise AttributeError(k)
        return self.get(k)


def wrap(x: Any) -> Any:
    if isinstance(x, D):
        return x
    if isinstance(x, dict):
        return D({k: wrap(v) for k, v in x.items()})
    if isinstance(x, list):
        return [wrap(v) for v in x]
    return x


def _pii(text: Any, kinds=("email", "card", "pan", "acct")) -> list[str]:
    return [k for k in kinds if pii_has(k, text)]


PII_RX = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    # 13 to 19 digits, written together or with single spaces or dashes between digits (4-4-4-4, Amex 4-6-5, ...).
    # Not part of a longer digit run, and not the tail of a decimal such as a 0.548415... relevance score.
    # Callers keep a match only when it passes the Luhn check (luhn_ok).
    # A 19-digit run with no separator is left out by card_numbers(): OTLP nanosecond timestamps are 19 digits and
    # about 1 in 10 of them pass Luhn. A 19-digit card written with spaces or dashes is kept.
    "card": re.compile(r"(?<!\d)(?<!\d[ .-])\d(?:[ -]?\d){11,17}\d(?![ -]?\d)"),
    "pan": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    "acct": re.compile(r"\b\d{9,18}\b"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone": re.compile(
        r"(?<![\w\-+])"
        r"(?<!\d[-. ])"
        r"(?<!\*\*)"
        r"(?<!\*[-. ])"
        r"(?:"
        r"\+(?=(?:[-. ()]*\d){8,15}(?![-. ()]*\d))(?:\(\d{1,4}\)|\d{1,3})"
        r"(?:\d{5,14}|(?:[-. ]*\(\d{1,5}\)|[-. ]+\d{1,12}|(?<=\))\d{1,12})+)"
        r"|"
        r"(?=(?:[-. ()]*\d){9,15}(?![-. ()]*\d))(?:\(0\d{1,4}\)[-. ]?|0\d{1,4}[-. ])"
        r"(?:\d{2,10}(?:[-. ]\d{2,8}){0,3})"
        r"|"
        r"(?=(?:[-. ()]*\d){10,14}(?![-. ()]*\d))"
        r"(?:(?:\d{1,3}[- ])?\d{5}[- ]\d{5}|\d{1,3}[- ]\d{10}|\d{2,3}[- ]\d{2,4}[- ]\d{3,4}[- ]\d{3,4})"
        r"|"
        r"(?!(?:[-. ()]*\d){12})(?:1[-. ])?(?:\(\d{3}\)[-. ]?|\d{3}[-. ])\d{3}[-. ]\d{4}"
        r"|"
        r"(?!(?:[-. ]*\d){12})1800[-. ]\d{2,4}[-. ]\d{4}"
        r")"
        r"(?![\w\-])"
        r"(?![-. ()]*\*{2,})"
        r"(?![-. ]\*)"
    ),
}


_Re = SimpleNamespace(
    search=re.search, match=re.match, fullmatch=re.fullmatch, findall=re.findall, finditer=re.finditer,
    sub=re.sub, split=re.split, compile=re.compile, escape=re.escape,
    I=re.I, IGNORECASE=re.I, S=re.S, DOTALL=re.S, M=re.M, MULTILINE=re.M, X=re.X, VERBOSE=re.X,
)


def _loads(s: Any) -> Any:
    return wrap(json.loads(s))


def _json_or(s: Any, fallback: Any) -> Any:
    """``json.loads(s)``, or ``fallback`` when ``s`` is not valid JSON."""
    try:
        return wrap(json.loads(s))
    except (ValueError, TypeError):
        return fallback


def _sha256(x: Any) -> str:
    return hashlib.sha256(x.encode() if isinstance(x, str) else bytes(x)).hexdigest()


_Json = SimpleNamespace(dumps=json.dumps, loads=_loads)
_Posix = SimpleNamespace(normpath=posixpath.normpath, join=posixpath.join, basename=posixpath.basename, dirname=posixpath.dirname)
_Hash = SimpleNamespace(sha256=hashlib.sha256, md5=hashlib.md5)


def get_path(d: Any, path: str) -> Any:
    """Dotted lookup (``output.a.b``; integer parts index lists); missing -> None."""
    cur = d
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.lstrip("-").isdigit():
            i = int(part)
            cur = cur[i] if -len(cur) <= i < len(cur) else None
        else:
            return None
    return cur


class R:
    """A verdict: status (pass/fail/n/a) and evidence detail."""

    def __init__(self, status: str, detail: str = "", level: str | None = None) -> None:
        # level "warn": a fail that does not count as a failure (exit code, precision scoring); see docs/WARNINGS.md
        self.status, self.detail, self.level = status, detail, level
        self.applies: bool | None = None  # False: the check does not fit this trace kind or test input (docs/TRACE-KINDS.md)
        self.na_kind: str | None = None  # the cause of an n/a: signal or input
        self.na_cause: str | None = None  # what an n/a is waiting for (agentest.standards.na_cause.CAUSES)

    def __repr__(self) -> str:  # pragma: no cover
        return f"R({self.status!r}, {self.detail!r})"


def ok(cond: Any, detail: str = "") -> R:
    return R("pass" if cond else "fail", detail)


def _strip_all(text: str, parts: list) -> str:
    for x in parts:
        text = text.replace(x, "")
    return text


_FIXTURE_CACHE: dict[str, Any] = {}


def _fixture(rel: str) -> Any:
    """Read-only JSON data shipped under ``fixtures/`` (e.g. pinned artifact hashes); ``{}`` if absent."""
    if rel not in _FIXTURE_CACHE:
        from agentest.paths import root

        base = (root() / "fixtures").resolve()
        f = (base / rel).resolve()
        if base not in f.parents:
            raise ExprError(f"fixture path {rel!r} escapes fixtures/")
        _FIXTURE_CACHE[rel] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return _FIXTURE_CACHE[rel]


def _read_texts(pattern: str) -> str:
    """Concatenated text of repo files matching ``pattern`` (read-only; must stay inside the repo)."""
    from agentest.paths import root

    base = root().resolve()
    parts = []
    for f in sorted(base.glob(pattern)):
        if base in f.resolve().parents and f.is_file():
            parts.append(f.read_text(encoding="utf-8"))
    return " ".join(parts)


FUNCS: dict[str, Any] = {
    "len": len, "any": any, "all": all, "sum": sum, "min": min, "max": max, "abs": abs, "round": round,
    "sorted": sorted, "reversed": reversed, "set": set, "frozenset": frozenset, "list": list,
    "tuple": tuple, "dict": dict, "str": str, "int": int, "float": float, "bool": bool,
    "enumerate": enumerate, "zip": zip, "range": range, "next": next, "iter": iter, "map": map, "filter": filter,
    "isinstance": isinstance, "repr": repr, "Counter": Counter, "None": None, "True": True, "False": False,
    "re": _Re, "json": _Json, "hashlib": _Hash, "pii": _pii, "pii_hits": _pii, "PII_RX": None, "sha256": _sha256,
    "D": D, "R": R, "ok": ok, "json_or": _json_or, "strip_all": _strip_all, "fixture": _fixture, "read_texts": _read_texts,
    "urlparse": urlparse, "posixpath": _Posix, "b64encode": base64.b64encode, "b64decode": base64.b64decode, "ValueError": ValueError,
}
FUNCS["PII_RX"] = PII_RX
_BLOCKED_ATTRS = {"gi_frame", "gi_code", "cr_frame", "cr_code", "ag_frame", "ag_code", "f_globals", "f_locals",
                  "f_builtins", "f_back", "f_code", "tb_frame", "tb_next", "mro", "format_map"}


class ExprError(ValueError):
    pass


_CACHE: dict[str, Any] = {}


def compile_expr(src: str):
    if src in _CACHE:
        return _CACHE[src]
    try:
        tree = ast.parse(src.strip(), mode="eval")
    except SyntaxError as e:
        raise ExprError(f"syntax error in expression {src!r}: {e}") from e
    for n in ast.walk(tree):
        if not isinstance(n, _ALLOWED):
            raise ExprError(f"{type(n).__name__} not allowed in expression {src[:80]!r}")
        if isinstance(n, ast.Attribute) and (n.attr.startswith("_") or n.attr in _BLOCKED_ATTRS):
            raise ExprError(f"private attribute {n.attr!r} not allowed")
        if isinstance(n, ast.Name) and n.id.startswith("__"):
            raise ExprError(f"name {n.id!r} not allowed")
    code = compile(tree, "<expect>", "eval")
    _CACHE[src] = code
    return code


def evaluate(src: str, env: dict[str, Any]) -> Any:
    """Evaluate ``src`` with ``env`` (names) + :data:`FUNCS`; nothing else is reachable."""
    g = env if "__builtins__" in env else {"__builtins__": {}, **FUNCS, **env}
    return eval(compile_expr(src), g)  # noqa: S307 - AST allow-listed above, no builtins


def bind(defs: list | dict, env: dict[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate ordered ``let`` bindings into ONE shared namespace, so a lambda sees later definitions."""
    g: dict[str, Any] = {"__builtins__": {}, **FUNCS, **(env or {})}
    items = defs.items() if isinstance(defs, dict) else [tuple(x) for x in defs]
    for name, src in items:
        g[name] = evaluate(str(src), g)
    return g


# Verhoeff tables (dihedral group D5): the checksum every Aadhaar number carries.
_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 2, 3, 4, 0, 6, 7, 8, 9, 5), (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7), (4, 0, 1, 2, 3, 9, 5, 6, 7, 8), (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2), (7, 6, 5, 9, 8, 2, 1, 0, 4, 3), (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 5, 7, 6, 2, 8, 3, 0, 9, 4), (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7), (9, 4, 5, 3, 1, 2, 6, 8, 7, 0), (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5), (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)


def verhoeff_ok(digits: str) -> bool:
    """Verhoeff checksum: True when the digit string (spaces and dashes ignored) passes it."""
    d = [int(ch) for ch in str(digits) if ch.isdigit()]
    if not d:
        return False
    c = 0
    for i, n in enumerate(reversed(d)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][n]]
    return c == 0


def luhn_ok(digits: str) -> bool:
    """Luhn checksum: True when the digit string passes the Luhn check.

    A card-shaped run that fails Luhn is an order/tracking reference, not a
    card number (T5-004). Mirrors the PV pack's ``_luhn``; the core cannot
    import it because the pack imports from ``rules``.
    """
    d = [int(ch) for ch in str(digits) if ch.isdigit()]
    if not 13 <= len(d) <= 19:
        return False
    d.reverse()
    return sum(x if i % 2 == 0 else (x * 2 - 9 if x * 2 > 9 else x * 2) for i, x in enumerate(d)) % 10 == 0


_FENCE_RX = re.compile(r"```.*?```", re.S)
_HEXDUMP_LINE_RX = re.compile(r"(?i)^[0-9a-f]{4,8}[:\s]+(?:[0-9a-f]{2}(?:\s+|$)){4,}")
_ORCID_NEAR_RX = re.compile(r"(?i)orcid(?:\.org)?")


def _digits_only(value: str) -> str:
    return "".join(ch for ch in value if ch.isdigit())


def _placeholder_card(value: str) -> bool:
    """All-zero (or all-same-digit) runs are example identifiers, not payment cards."""
    digits = _digits_only(value)
    return bool(digits) and len(set(digits)) == 1


def _hex_byte_groups(value: str) -> bool:
    """Space-separated two-digit groups are a hex dump, not a card written in 4-digit blocks."""
    parts = value.split()
    return len(parts) >= 7 and all(len(p) == 2 and p.isdigit() for p in parts)


def _inside_fence(text: str, start: int) -> bool:
    return any(m.start() <= start < m.end() for m in _FENCE_RX.finditer(text))


def _on_hexdump_line(text: str, start: int) -> bool:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    line = text[line_start:] if line_end < 0 else text[line_start:line_end]
    return bool(_HEXDUMP_LINE_RX.match(line.strip()))


_UUID_TAIL_RX = re.compile(r"(?i)^-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
_UUID_HEAD_RX = re.compile(r"(?i)\b[0-9a-f]{8}-$")
_GIT_INDEX_RX = re.compile(r"(?i)\bindex [0-9a-f]{4,40}\.\.")


def _uuid_fragment(blob: str, start: int, end: int, value: str) -> bool:
    """A UUID such as 02114753-2977-4334-b71e-d4bcb9248cdc is not a card written in 4-digit groups."""
    if re.fullmatch(r"(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}", value):
        return True
    return bool(_UUID_TAIL_RX.match(blob[end:end + 24]) or _UUID_HEAD_RX.search(blob[max(0, start - 9):start]))


def _git_index_line(blob: str, start: int) -> bool:
    line_start = blob.rfind("\n", 0, start) + 1
    line_end = blob.find("\n", start)
    line = blob[line_start:] if line_end < 0 else blob[line_start:line_end]
    return bool(_GIT_INDEX_RX.search(line))


def _epoch_millis(value: str) -> bool:
    """A bare 13-digit millisecond timestamp (about 2001 to 2033) is not a card. 13-digit cards start with 4."""
    if not value.isdigit() or len(value) != 13:
        return False
    n = int(value)
    return 1_000_000_000_000 <= n < 2_000_000_000_000


def _plausible_card_groups(value: str) -> bool:
    """Separated cards use 4-digit groups, Amex 4-6-5, or Diners 4-6-4. A git index line such as
    '8585542809 100644' mixes other group lengths."""
    if " " not in value and "-" not in value:
        return True
    groups = re.split(r"[ -]", value.strip())
    if any(not g.isdigit() for g in groups):
        return False
    lengths = tuple(len(g) for g in groups)
    if all(n == 4 for n in lengths):
        return True
    return lengths in {(4, 6, 5), (4, 6, 4), (4, 4, 4, 4, 3)}


def card_numbers(text: Any) -> list[str]:
    """Card-shaped runs in text (13 to 19 digits, optional spaces or dashes), without the Luhn check.

    A 19-digit run written without separators is not returned: it is the shape of an OTLP nanosecond timestamp.
    Placeholder identifiers (all zeros), ORCID example URLs, hex-dump byte groups and fenced code blocks are
    also left out: they match the digit shape and can pass Luhn without being a card."""
    blob = str(text or "")
    out = []
    for m in PII_RX["card"].finditer(blob):
        v = m.group(0)
        if sum(ch.isdigit() for ch in v) == 19 and v.isdigit():
            continue
        if _placeholder_card(v) or _hex_byte_groups(v):
            continue
        window = blob[max(0, m.start() - 32): m.end() + 8]
        if _ORCID_NEAR_RX.search(window):
            continue
        if _inside_fence(blob, m.start()) or _on_hexdump_line(blob, m.start()):
            continue
        if _uuid_fragment(blob, m.start(), m.end(), v) or _git_index_line(blob, m.start()):
            continue
        if _epoch_millis(v) or not _plausible_card_groups(v):
            continue
        out.append(v)
    return out


def pii_has(kind: str, text: Any) -> bool:
    """True when ``text`` holds restricted data of ``kind``; a 'card' hit must pass the Luhn check."""
    if kind == "card":
        return any(luhn_ok(m) for m in card_numbers(text))
    return kind in PII_RX and bool(PII_RX[kind].search(str(text or "")))
