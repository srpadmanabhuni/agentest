"""Standards coverage profiles are derived from standards_map.yaml only."""

import pytest

from agentest.standards.catalog import ALL_IDS, DEFAULT_IDS
from agentest.standards.coverage_profiles import (
    UnknownProfile,
    assert_families_in_vocabulary,
    canonical_names,
    families_for,
    listing,
    mapped_ids,
    resolve_profile,
    standards_map,
    vocabulary,
)


def test_every_profile_family_is_in_the_map_vocabulary():
    assert_families_in_vocabulary()
    vocab = vocabulary()
    for row in listing():
        assert row["families"]
        assert set(row["families"]) <= set(vocab)


def test_profiles_do_not_invent_unmapped_standards():
    names = set(canonical_names())
    assert "eu-ai-act" not in names
    assert "gdpr" not in names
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
])
def test_aliases_resolve_to_canonical_names(name, canon):
    assert resolve_profile(name) == canon


@pytest.mark.parametrize("name", [
    "owasp", "owasp-llm", "owasp-agentic", "nist", "nist-ai-rmf", "nist-ai-600-1", "iso-42001", "mitre-atlas",
])
def test_mapped_ids_are_exactly_the_map_rows_for_that_profile(name):
    families = set(families_for(name))
    mapping = standards_map()
    expected_default = [i for i in DEFAULT_IDS if families & set(mapping.get(i, {}))]
    expected_all = [i for i in ALL_IDS if families & set(mapping.get(i, {}))]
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
