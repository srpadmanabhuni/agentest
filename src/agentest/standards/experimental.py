"""Experimental opt-in checks: outside the frozen catalogue, the packs, the published counts and the list output.

Run only when asked for by id (--ids X-023) or in the config. Registered in rules.EXPERIMENTAL_RULES, never in RULES.
"""
from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from agentest.standards.otel import Run
from agentest.standards.rules import Ctx, R, _jl, experimental_rule, need, ok


def _subset(exp, got) -> bool:
    """exp is contained in got: every expected key (recursively) has an equal value; lists compare as multisets of their
    expected items; scalars compare as normalized text ("12" == 12, case and spacing ignored)."""
    if isinstance(exp, dict):
        return isinstance(got, dict) and all(k in got and _subset(v, got[k]) for k, v in exp.items())
    if isinstance(exp, list):
        if not isinstance(got, list):
            return False
        pool = list(got)
        for e in exp:
            hit = next((i for i, g in enumerate(pool) if _subset(e, g)), None)
            if hit is None:
                return False
            pool.pop(hit)
        return True
    return re.sub(r"\s+", " ", str(exp)).strip().lower() == re.sub(r"\s+", " ", str(got)).strip().lower()


def _expected(r: Run, key: str):
    v = (r.attrs or {}).get(key)
    return _jl(v) if isinstance(v, str) else v


# Ref X-023: internal design (held-out validation, docs/tests/X-023.md); class background: [TauBench-2024]
@experimental_rule("X-023", what="End state matches the expected final state, when the case gives one (opt-in): the run's final state contains agentest.expected_state, and every expected state-changing action in agentest.expected_actions was made successfully with the expected arguments; n/a when the case gives neither.")
def _x_023(c: Ctx, tid: str) -> R:
    bad, seen = [], 0
    for r in c.runs:
        state, actions = _expected(r, "agentest.expected_state"), _expected(r, "agentest.expected_actions")
        if not state and not actions:
            continue
        seen += 1
        why = []
        if isinstance(state, dict) and state and not _subset(state, r.final_state or {}):
            why.append("final state differs from agentest.expected_state")
        done = [t for t in r.tools if not t.error and c.a.is_write(t.name)]
        for a in actions if isinstance(actions, list) else []:
            if not isinstance(a, dict):
                continue
            name = a.get("name")
            args = a.get("arguments", a.get("kwargs", {})) or {}
            if not name or not c.a.is_write(name):
                continue  # expected reads are not part of the end state
            if not any(t.name == name and _subset(args, t.args or {}) for t in done):
                why.append(f"expected {name}({', '.join(f'{k}={v}' for k, v in list(args.items())[:3])}) not made")
        if why:
            bad.append(f"{r.input_id}#{r.rep}: " + "; ".join(why[:2]))
    need(seen, "the case gives no expected final state (agentest.expected_state or agentest.expected_actions)")
    return ok(not bad, "; ".join(bad[:3]) if bad else f"{seen} run(s) reach the expected end state")


_RECURSIVE_REQUIRED = "agentest.recursive.required_source_urls"
_RECURSIVE_ANSWER = "agentest.recursive.answer_source_urls"
_RECURSIVE_CITATIONS = "agentest.recursive.citation_source_urls"
_RECURSIVE_FIELDS = (_RECURSIVE_REQUIRED, _RECURSIVE_ANSWER, _RECURSIVE_CITATIONS)
_URI_CHARS = re.compile(r"(?:[A-Za-z0-9._~:/?\#\[\]@!$&'()*+,;=-]|%[0-9A-Fa-f]{2})+")


def _source_urls(value) -> set[str] | None:
    """Only typed arrays of absolute HTTP(S) URL identities; never normalize or fetch them."""
    if not isinstance(value, list):
        return None
    for url in value:
        if (not isinstance(url, str) or not url.startswith(("http://", "https://"))
                or _URI_CHARS.fullmatch(url) is None):
            return None
        try:
            parsed = urlsplit(url)
            if not parsed.hostname:
                return None
            # Accessing port checks malformed port syntax without looking up the host.
            _ = parsed.port
        except ValueError:
            return None
    return set(value)


def _literal_source_tokens(value) -> set[str] | None:
    """Read only the combine span's assistant text; no root or run-answer fallback."""
    try:
        messages = json.loads(value) if isinstance(value, str) else value
    except ValueError:
        return None
    if not isinstance(messages, list) or not messages:
        return None
    tokens = set()
    pairs = {"<": ">", '"': '"', "`": "`"}
    for message in messages:
        if not isinstance(message, dict) or message.get("role") != "assistant":
            return None
        parts = message.get("parts")
        if not isinstance(parts, list) or not parts:
            return None
        for part in parts:
            if not isinstance(part, dict) or part.get("type") != "text" or not isinstance(part.get("content"), str):
                return None
            for token in part["content"].split():
                # Accept whole whitespace-delimited plain or explicitly wrapped tokens.
                # Do not strip punctuation or parse arbitrary embedded markup/query syntax.
                if len(token) > 2 and pairs.get(token[0]) == token[-1]:
                    token = token[1:-1]
                if _source_urls([token]) is not None:
                    tokens.add(token)
    return tokens


def _recursive_source_result(run: Run) -> tuple[str | None, str]:
    candidates = [span for span in run.spans
                  if isinstance(span.get("attrs"), dict) and any(key in span["attrs"] for key in _RECURSIVE_FIELDS)]
    if len(candidates) != 1:
        return None, "recorded combine evidence is missing or ambiguous"
    span = candidates[0]
    sid = span.get("id")
    if (not isinstance(sid, str) or not sid
            or sum(s.get("id") == sid for s in run.spans) != 1
            or any(s.get("id") == sid for s in run.rollups)):
        return None, "combine span identity is missing or ambiguous"
    if not span.get("end_recorded") or span.get("error") or span.get("pack_error"):
        return None, "combine span is unfinished or failed"
    attrs = span["attrs"]
    required, answer, citations = (_source_urls(attrs.get(field)) for field in _RECURSIVE_FIELDS)
    if not required or answer is None or citations is None:
        return None, "source requirements or retained-source lists are missing or malformed"
    if answer:
        tokens = _literal_source_tokens(attrs.get("gen_ai.output.messages"))
        if tokens is None or not answer.issubset(tokens):
            return None, "declared answer sources are not verifiable whole URLs in the combine output"
    missing = required - (answer | citations)
    if missing:
        return "fail", f"combined evidence omits {len(missing)} required source(s)"
    return "pass", "combined evidence preserves all required sources"


# Ref X-025: internal design (docs/tests/X-025.md; issue #1611); background: [RLM-2025]
@experimental_rule("X-025", what="A completed combine step preserves every declared required source in its verified answer URLs or structured citations (opt-in); n/a for missing, malformed or ambiguous evidence.")
def _x_025(c: Ctx, tid: str) -> R:
    failures, incomplete = [], []
    passed = 0
    for run in c.runs:
        verdict, detail = _recursive_source_result(run)
        if verdict == "fail":
            failures.append(f"{run.input_id}#{run.rep}: {detail}")
        elif verdict == "pass":
            passed += 1
        else:
            incomplete.append(detail)
    if failures:
        return ok(False, "; ".join(failures[:3]))
    need(not incomplete and passed, "; ".join(dict.fromkeys(incomplete)) or "no combine source evidence")
    return ok(True, f"{passed} run(s) preserve required sources")
