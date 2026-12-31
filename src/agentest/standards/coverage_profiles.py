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
    "gdpr": {
        "families": ("gdpr",),
        "title": "Regulation (EU) 2016/679 (GDPR)",
        "aliases": ("gdpr-2016",),
    },
    "dpdp": {
        "families": ("dpdp",),
        "title": "India Digital Personal Data Protection Act 2023 and DPDP Rules 2025",
        "aliases": ("dpdp-act", "india-dpdp"),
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


class EmptyProfileArgument(ValueError):
    """``--profile`` was given with no name."""

    def __init__(self):
        known = ", ".join(canonical_names())
        super().__init__(
            f"profile name is empty; available profiles: {known}. "
            "List them with: agentest list --profiles"
        )


class StandardsMapError(ValueError):
    """``standards_map.yaml`` is missing, unreadable, or structurally invalid."""


class EmptyProfile(ValueError):
    """A profile resolved, but the map associates no checks with it."""

    def __init__(self, name: str):
        self.name = name
        super().__init__(
            f"profile {name!r} maps to no checks in standards_map.yaml; "
            "refusing to run the default set"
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


def map_path() -> Path:
    return Path(__file__).with_name("standards_map.yaml")


def clear_map_cache() -> None:
    _map_doc.cache_clear()


def _validate_map(doc: object, path: Path) -> dict:
    if not isinstance(doc, dict):
        raise StandardsMapError(f"{path} must be a YAML mapping with vocabulary and map")
    vocab = doc.get("vocabulary")
    mapping = doc.get("map")
    if not isinstance(vocab, dict) or not vocab:
        raise StandardsMapError(f"{path} is missing a non-empty vocabulary mapping")
    if not isinstance(mapping, dict) or not mapping:
        raise StandardsMapError(f"{path} is missing a non-empty map of check IDs")
    for fam, entries in vocab.items():
        if not isinstance(fam, str) or not isinstance(entries, dict):
            raise StandardsMapError(f"{path}: vocabulary family {fam!r} must be a mapping of control IDs")
    for cid, refs in mapping.items():
        if not isinstance(cid, str) or not isinstance(refs, dict):
            raise StandardsMapError(f"{path}: map row {cid!r} must be a mapping of standard families")
        for fam, codes in refs.items():
            if fam not in vocab:
                raise StandardsMapError(f"{path}: {cid} names unknown family {fam!r}")
            if not isinstance(codes, list) or not all(isinstance(c, str) for c in codes):
                raise StandardsMapError(f"{path}: {cid} family {fam!r} must be a list of control IDs")
    missing = [(name, fam) for name, spec in _PROFILES.items() for fam in spec["families"] if fam not in vocab]
    if missing:
        raise StandardsMapError(f"{path}: coverage profile families missing from vocabulary: {missing}")
    return doc


@lru_cache(maxsize=1)
def _map_doc() -> dict:
    import yaml

    path = map_path()
    if not path.is_file():
        raise StandardsMapError(f"{path} is missing; coverage profiles need the reviewed standards map")
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as e:
        raise StandardsMapError(f"{path} could not be read ({e})") from e
    try:
        loaded = yaml.safe_load(raw)
    except yaml.YAMLError as e:
        raise StandardsMapError(f"{path} is not valid YAML ({e})") from e
    return _validate_map(loaded, path)


def vocabulary() -> dict:
    return dict(_map_doc().get("vocabulary") or {})


def standards_map() -> dict:
    return dict(_map_doc().get("map") or {})


def canonical_names() -> list[str]:
    return list(_PROFILES)


def resolve_profile(name: str) -> str:
    if name is None or not str(name).strip():
        raise EmptyProfileArgument()
    key = _norm(str(name))
    canon = _alias_index().get(key)
    if canon is None:
        raise UnknownProfile(name)
    _map_doc()  # fail closed if the map cannot be used
    return canon


def families_for(name: str) -> tuple[str, ...]:
    return tuple(_PROFILES[resolve_profile(name)]["families"])


def profile_title(name: str) -> str:
    return str(_PROFILES[resolve_profile(name)]["title"])


def mapped_ids(name: str, *, default_only: bool = True) -> list[str]:
    """Catalogue IDs whose standards map row names at least one family of this profile."""
    from agentest.standards.catalog import ALL_IDS, DEFAULT_IDS

    families = set(families_for(name))
    pool = list(DEFAULT_IDS if default_only else ALL_IDS)
    from agentest.standards.packs import rows as pack_rows

    pool.extend(i for i in pack_rows() if i not in pool)
    mapping = standards_map()
    return [i for i in pool if families & set(mapping.get(i, {}))]


def require_mapped_ids(name: str, *, default_only: bool = True) -> list[str]:
    ids = mapped_ids(name, default_only=default_only)
    if not ids:
        raise EmptyProfile(resolve_profile(name))
    return ids


def listing() -> list[dict]:
    """Canonical profiles with the map families they select. No check counts."""
    _map_doc()
    rows = []
    for name in canonical_names():
        spec = _PROFILES[name]
        rows.append({
            "name": name,
            "title": spec["title"],
            "families": list(spec["families"]),
        })
    return rows


def filter_mapped(res: dict, name: str, *, keep_ids: set[str] | frozenset[str] | None = None) -> dict:
    """Keep IDs mapped to the profile, plus any explicitly kept pack IDs."""
    keep = set(require_mapped_ids(name, default_only=False))
    if keep_ids:
        keep.update(keep_ids)
    return {
        agent: {i: cell for i, cell in row.items() if i in keep}
        for agent, row in res.items()
    }


def prepare_profile(name: str | None) -> str | None:
    """Resolve and validate a profile name. ``None`` means no profile was requested."""
    if name is None:
        return None
    canon = resolve_profile(name)
    require_mapped_ids(canon, default_only=True)
    return canon


def assert_families_in_vocabulary() -> None:
    vocab = vocabulary()
    missing = [(name, fam) for name, spec in _PROFILES.items() for fam in spec["families"] if fam not in vocab]
    if missing:
        raise RuntimeError(f"coverage profile families missing from standards_map.yaml vocabulary: {missing}")
