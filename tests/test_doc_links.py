"""Every relative Markdown link in the docs resolves to an existing file (anchors and external URLs are skipped)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = ("fixtures/", ".venv/", "build/", "dist/")
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")


def _md():
    for p in sorted(ROOT.rglob("*.md")):
        rel = p.relative_to(ROOT).as_posix()
        if not rel.startswith(SKIP) and "/." not in "/" + rel:
            yield p


def test_internal_markdown_links_resolve():
    bad = []
    for p in _md():
        text = re.sub(r"```[\s\S]*?```|`[^`\n]*`", "", p.read_text(encoding="utf-8"))
        for target in LINK.findall(text):
            if re.match(r"[a-z]+:|#|mailto:", target):
                continue
            path = target.split("#")[0]
            if path and not (p.parent / path).exists():
                bad.append(f"{p.relative_to(ROOT)} -> {target}")
    assert not bad, bad


def test_readme_links_doc_index_and_gates():
    r = (ROOT / "README.md").read_text(encoding="utf-8")
    for t in ("docs/README.md", "docs/NO-LOCK-IN.md", "docs/standards/AGENT-INDEPENDENCE-AUDIT.md"):
        assert t in r, t


# The only Hugging Face links allowed: the README badge and Catalogue section (launch-day cross-links, incl. the report-card Space).
HF_ALLOWED = {
    "docs/blog/public-agent-traces.md": {  # public trace datasets cited by the write-up
        "https://huggingface.co/datasets/Exgentic/traces-v2",
        "https://huggingface.co/datasets/nebius/SWE-agent-trajectories",
    },
    "docs/blog/public-agent-traces/scripts/prepare_traces.py": {  # pinned downloads of those same public datasets
        "https://huggingface.co/datasets/Exgentic/traces-v2",
        "https://huggingface.co/datasets/Exgentic/traces-v2/resolve/{EXG_REV}/data/train/{i:04d}.parquet",
        "https://huggingface.co/datasets/nebius/SWE-agent-trajectories",
        "https://huggingface.co/datasets/nebius/SWE-agent-trajectories/resolve/{SWE_REV}/data/train-{i:05d}-of-00012.parquet",
    },
    "README.md": {
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
        "https://huggingface.co/srinivaspadmanabhuni/agentic-ai-reference-agents",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentic-ai-reference-agents-viewer",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentest-assurance-report-card",  # Assurance Report Card Space (GitHub-to-HF path)
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentest-assurance-report-card/blob/main/samples/SAMPLE_OUTPUT.md",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentic-ai-test-checklist-demo",  # Related line: checklist browser Space
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentest-trace-checker",  # browser trace checker Space, linked under the install block
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110#use-this-checklist-without-agentest",  # tester path: manual use
    },
    "docs/INSTALL-AND-QUICKSTART.md": {  # moved from the README
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
    },
    "docs/ABOUT.md": {  # #182 added the same catalogue link the README already allows
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
    },
    "docs/CATALOGUE-AND-HF.md": {  # moved from the README
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentest-assurance-report-card",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentest-assurance-report-card/blob/main/samples/SAMPLE_OUTPUT.md",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentic-ai-reference-agents-viewer",
        "https://huggingface.co/srinivaspadmanabhuni/agentic-ai-reference-agents",
    },
    "docs/README-MORE.md": {  # sections moved from the README keep the README's own links
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110#use-this-checklist-without-agentest",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentest-assurance-report-card",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentic-ai-reference-agents-viewer",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentic-ai-test-checklist-demo",
        "https://huggingface.co/srinivaspadmanabhuni/agentic-ai-reference-agents",
    },
    "SUPPORT.md": {"https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110/discussions"},
    "docs/testers/QUICKSTART.md": {  # tester quickstart points at the same catalogue the README already links
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
    },
    "src/agentest/standards/hub.py": {  # the opt-in, pinned catalogue fetch (offline by default)
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
    },
    "scripts/check_hf_dataset_counts.py": {  # release-time Hub dataset count check
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
    },
    # "Why agentest" guides link the same catalogue the README links
    "docs/guides/WHY-AGENTEST-FOR-TESTERS.md": {"https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110"},
    "docs/guides/WHY-AGENTEST-FOR-DEVELOPERS.md": {"https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110"},
    # test-planning guide and course exercise link the same catalogue (used as a test plan and course material)
    "docs/guides/TEST-PLANNING-WITH-THE-CHECKLIST.md": {"https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110"},
    "examples/course/README.md": {"https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110"},
    "docs/START_HERE.md": {"https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110"},
    "docs/AGENT-FAILURE-REPORT.md": {"https://huggingface.co/srinivaspadmanabhuni/agentic-ai-reference-agents"},
    "docs/CHALLENGE.md": {"https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110"},
    "docs/CHECKLIST-AND-AGENTEST.md": {  # relationship page for the same catalogue the README links
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
    },
    "docs/BLIND-TEST.md": {
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
        "https://huggingface.co/srinivaspadmanabhuni/agentic-ai-reference-agents",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentic-ai-reference-agents-viewer",
    },
    "tests/test_llms_full.py": {  # asserts the Pages sameAs list includes the same catalogue the README links
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
    },
    "pyproject.toml": {  # PyPI project.urls, same catalogue and report-card Space the README already links
        "https://huggingface.co/datasets/srinivaspadmanabhuni/agentic-ai-test-checklist-110",
        "https://huggingface.co/spaces/srinivaspadmanabhuni/agentest-assurance-report-card",
    },
}
HF_URL = re.compile(r"(?:https?://)?(?:[\w-]+\.)?(?:huggingface\.co|(?<![\w.])hf\.co)/[^\s)\]>\"'`]*")
HF_ANY = re.compile(r"huggingface\.co|(?<![\w.])hf\.co/")


def test_no_hf_links():
    hits = []
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT).as_posix()
        if not (p.is_file() and p.suffix in {".md", ".py", ".toml", ".yml", ".yaml", ".json", ".cff"}) \
                or rel.startswith((".venv/", ".git/", "build/", "examples/integrations/")) or p.name in {"test_refs.py", "test_doc_links.py"}:
            continue  # examples/integrations/ are opt-in loaders of the HF catalogue; test_refs.py is the other no-HF guard; this file holds the allowlist
        text = p.read_text(errors="ignore")
        allowed = HF_ALLOWED.get(rel, set())
        urls = HF_URL.findall(text)
        bad = [u for u in urls if u not in allowed]
        # any mention not captured as an exact allowed URL (e.g. a bare host) is also a hit
        stripped = HF_URL.sub("", text)
        if bad or HF_ANY.search(stripped):
            hits.append((rel, bad))
    assert not hits, hits


def test_hf_allowlist_is_exact():
    """Allowed HF URLs are exact matches: a different HF path in README.md is still rejected."""
    allowed = HF_ALLOWED["README.md"]
    assert "https://huggingface.co/datasets/someone/else" not in allowed
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert set(HF_URL.findall(text)) <= allowed
