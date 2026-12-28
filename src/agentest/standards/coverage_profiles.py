"""Standards coverage profiles: named check selections from ``standards_map.yaml``.

A profile keeps the catalogue checks that the reviewed map associates with a
standard. The mapping is coverage evidence for those checks. It is not a
certification and not a compliance determination.

Only families present in the map vocabulary are offered. Names that are not
mapped there are rejected.
"""
# Ref: src/agentest/standards/standards_map.yaml (vocabulary and per-ID map).

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

# Canonical names are the memorable CLI values. Combined names (owasp, nist)
# select every mapped family of that publisher. Aliases include vocabulary keys.
_PROFILES: dict[str, dict] = {
    "owasp": {
        "families": ("owasp_llm_2025", "owasp_agentic_threats_v1"),
        "title": "OWASP Top 10 for LLM Applications 2025 and OWASP Agentic Threats and Mitigations v1",
        "aliases": (),
    },
    "owasp-llm": {
        "families": ("owasp_llm_2025",),
        "title": "OWASP Top 10 for LLM Applications 2025",
        "aliases": ("owasp-llm-2025", "owasp_llm_2025"),
    },
    "owasp-agentic": {
        "families": ("owasp_agentic_threats_v1",),
        "title": "OWASP Agentic AI Threats and Mitigations v1",
        "aliases": ("owasp_agentic_threats_v1", "owasp-agentic-threats"),
    },
    "nist": {
        "families": ("nist_ai_rmf", "nist_ai_600_1"),
        "title": "NIST AI RMF 1.0 MEASURE and NIST AI 600-1 generative AI risks",
        "aliases": (),
    },
    "nist-ai-rmf": {
        "families": ("nist_ai_rmf",),
        "title": "NIST AI RMF 1.0 MEASURE",
        "aliases": ("nist_ai_rmf", "nist-rmf"),
    },
    "nist-ai-600-1": {
        "families": ("nist_ai_600_1",),
        "title": "NIST AI 600-1 generative AI risks",
        "aliases": ("nist_ai_600_1", "nist-600-1"),
    },
    "iso-42001": {
        "families": ("iso_42001_annex_a",),
        "title": "ISO/IEC 42001:2023 Annex A",
        "aliases": ("iso_42001_annex_a", "iso-42001-annex-a", "iso42001"),
    },
    "mitre-atlas": {
        "families": ("mitre_atlas",),
        "title": "MITRE ATLAS",
        "aliases": ("mitre_atlas", "atlas", "mitre"),
    },
}


class UnknownProfile(ValueError):
    """``--profile`` named a value that is not a mapped standards coverage profile."""

    def __init__(self, name: str):
        self.name = name
        known = ", ".join(canonical_names())
        super().__init__(
            f"unknown profile {name!r}; available profiles: {known}. "
            "List them with: agentest list --profiles"
        )


def _norm(name: str) -> str:
    return name.strip().lower().replace("_", "-")


@lru_cache(maxsize=1)
def _alias_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for canon, spec in _PROFILES.items():
        index[_norm(canon)] = canon
        for alias in spec["aliases"]:
            index[_norm(alias)] = canon
        if len(spec["families"]) == 1:
            index[_norm(spec["families"][0])] = canon
    return index


@lru_cache(maxsize=1)
def _map_doc() -> dict:
    import yaml

    path = Path(__file__).with_name("standards_map.yaml")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def vocabulary() -> dict:
    return dict(_map_doc().get("vocabulary") or {})


def standards_map() -> dict:
    return dict(_map_doc().get("map") or {})


def canonical_names() -> list[str]:
    return list(_PROFILES)


def resolve_profile(name: str) -> str:
    key = _norm(name)
    canon = _alias_index().get(key)
    if canon is None:
        raise UnknownProfile(name)
    return canon


def families_for(name: str) -> tuple[str, ...]:
    return tuple(_PROFILES[resolve_profile(name)]["families"])


def profile_title(name: str) -> str:
    return str(_PROFILES[resolve_profile(name)]["title"])


def mapped_ids(name: str, *, default_only: bool = True) -> list[str]:
    """Catalogue IDs whose standards map row names at least one family of this profile."""
    from agentest.standards.catalog import ALL_IDS, DEFAULT_IDS

    families = set(families_for(name))
    pool = DEFAULT_IDS if default_only else ALL_IDS
    mapping = standards_map()
    return [i for i in pool if families & set(mapping.get(i, {}))]


def listing() -> list[dict]:
    """Canonical profiles with the map families they select. No check counts."""
    rows = []
    for name in canonical_names():
        spec = _PROFILES[name]
        rows.append({
            "name": name,
            "title": spec["title"],
            "families": list(spec["families"]),
        })
    return rows


def filter_mapped(res: dict, name: str) -> dict:
    """Drop catalogue IDs that the profile does not map. Pack and plugin IDs stay."""
    from agentest.standards.catalog import ALL_IDS

    keep = set(mapped_ids(name, default_only=False))
    catalogue = set(ALL_IDS)
    return {
        agent: {i: cell for i, cell in row.items() if i not in catalogue or i in keep}
        for agent, row in res.items()
    }


def assert_families_in_vocabulary() -> None:
    vocab = vocabulary()
    missing = [(name, fam) for name, spec in _PROFILES.items() for fam in spec["families"] if fam not in vocab]
    if missing:
        raise RuntimeError(f"coverage profile families missing from standards_map.yaml vocabulary: {missing}")
