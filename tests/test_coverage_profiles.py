"""Standards coverage profiles are derived from standards_map.yaml only."""

import pytest

from agentest.standards import coverage_profiles
from agentest.standards.catalog import ALL_IDS, DEFAULT_IDS
from agentest.standards.coverage_profiles import (
    EmptyProfile,
    EmptyProfileArgument,
    StandardsMapError,
    UnknownProfile,
    assert_families_in_vocabulary,
    canonical_names,
    families_for,
    listing,
    mapped_ids,
    prepare_profile,
    resolve_profile,
    standards_map,
    vocabulary,
)


@pytest.fixture(autouse=True)
def _restore_map_cache():
    coverage_profiles.clear_map_cache()
    yield
    coverage_profiles.clear_map_cache()


def test_every_profile_family_is_in_the_map_vocabulary():
    assert_families_in_vocabulary()
    vocab = vocabulary()
    for row in listing():
        assert row["families"]
        assert set(row["families"]) <= set(vocab)


def test_profiles_do_not_invent_unmapped_standards():
    names = set(canonical_names())
    assert "eu-ai-act" not in names
    assert "gdpr" in names
    assert "dpdp" in names
    with pytest.raises(UnknownProfile, match="unknown profile 'eu-ai-act'"):
        resolve_profile("eu-ai-act")
    assert "eu_ai_act" not in vocabulary()


@pytest.mark.parametrize("name, canon", [
    ("owasp", "owasp"),
    ("OWASP", "owasp"),
    ("owasp-llm", "owasp-llm"),
    ("owasp_llm_2025", "owasp-llm"),
    ("owasp-agentic", "owasp-agentic"),
    ("nist", "nist"),
    ("nist-ai-rmf", "nist-ai-rmf"),
    ("nist_ai_rmf", "nist-ai-rmf"),
    ("nist-ai-600-1", "nist-ai-600-1"),
    ("iso-42001", "iso-42001"),
    ("iso_42001_annex_a", "iso-42001"),
    ("mitre-atlas", "mitre-atlas"),
    ("atlas", "mitre-atlas"),
    ("gdpr", "gdpr"),
    ("GDPR", "gdpr"),
    ("dpdp", "dpdp"),
    ("india-dpdp", "dpdp"),
])
def test_aliases_resolve_to_canonical_names(name, canon):
    assert resolve_profile(name) == canon


@pytest.mark.parametrize("name", [
    "owasp", "owasp-llm", "owasp-agentic", "nist", "nist-ai-rmf", "nist-ai-600-1", "iso-42001", "mitre-atlas", "gdpr", "dpdp",
])
def test_mapped_ids_are_exactly_the_map_rows_for_that_profile(name):
    from agentest.standards.packs import rows as pack_rows

    families = set(families_for(name))
    mapping = standards_map()
    pack_ids = [i for i in pack_rows() if families & set(mapping.get(i, {}))]
    expected_default = [i for i in DEFAULT_IDS if families & set(mapping.get(i, {}))] + pack_ids
    expected_all = [i for i in ALL_IDS if families & set(mapping.get(i, {}))] + pack_ids
    assert mapped_ids(name) == expected_default
    assert mapped_ids(name, default_only=False) == expected_all
    assert expected_default
    assert set(expected_default) <= set(expected_all)


def test_combined_owasp_is_the_union_of_the_two_owasp_families():
    assert set(mapped_ids("owasp")) == set(mapped_ids("owasp-llm")) | set(mapped_ids("owasp-agentic"))


def test_combined_nist_is_the_union_of_the_two_nist_families():
    assert set(mapped_ids("nist")) == set(mapped_ids("nist-ai-rmf")) | set(mapped_ids("nist-ai-600-1"))


def test_unknown_profile_lists_available_names():
    with pytest.raises(UnknownProfile) as err:
        resolve_profile("not-a-standard")
    msg = str(err.value)
    assert "unknown profile 'not-a-standard'" in msg
    assert "agentest list --profiles" in msg
    for name in canonical_names():
        assert name in msg


def test_empty_profile_name_is_rejected():
    with pytest.raises(EmptyProfileArgument, match="profile name is empty"):
        resolve_profile("")
    with pytest.raises(EmptyProfileArgument, match="profile name is empty"):
        resolve_profile("   ")


def test_missing_map_raises_standards_map_error(tmp_path, monkeypatch):
    missing = tmp_path / "no-such-map.yaml"
    monkeypatch.setattr(coverage_profiles, "map_path", lambda: missing)
    coverage_profiles.clear_map_cache()
    with pytest.raises(StandardsMapError, match="is missing"):
        standards_map()


def test_malformed_map_raises_standards_map_error(tmp_path, monkeypatch):
    path = tmp_path / "standards_map.yaml"
    path.write_text("[]\n", encoding="utf-8")
    monkeypatch.setattr(coverage_profiles, "map_path", lambda: path)
    coverage_profiles.clear_map_cache()
    with pytest.raises(StandardsMapError, match="vocabulary and map"):
        listing()


def test_empty_profile_mapping_does_not_fall_back_to_the_default_set(tmp_path, monkeypatch):
    path = tmp_path / "standards_map.yaml"
    path.write_text(
        "vocabulary:\n"
        "  owasp_llm_2025: {LLM01: Prompt Injection}\n"
        "  owasp_agentic_threats_v1: {T1: Memory Poisoning}\n"
        "  nist_ai_rmf: {MEASURE 2.5: valid}\n"
        "  nist_ai_600_1: {Confabulation: risk}\n"
        "  iso_42001_annex_a: {A.6.2.4: verification}\n"
        "  mitre_atlas: {AML.T0053: tool}\n"
        "  gdpr: {Art. 5: principles}\n"
        "  dpdp: {s.8: obligations}\n"
        "map:\n"
        "  T1-001:\n"
        "    nist_ai_rmf: [MEASURE 2.5]\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(coverage_profiles, "map_path", lambda: path)
    coverage_profiles.clear_map_cache()
    with pytest.raises(EmptyProfile, match="maps to no checks"):
        prepare_profile("owasp")
