"""The free trace audit: issue text -> parsing -> agentest -> a markdown comment (scripts/trace_audit.py).

The issue text is untrusted, so these tests cover the parsing limits, the way input is shown in the comment, and the shape of
the workflow that runs it. Nothing here needs the network or a model.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("trace_audit", ROOT / "scripts" / "trace_audit.py")
ta = importlib.util.module_from_spec(_spec)
sys.modules["trace_audit"] = ta
_spec.loader.exec_module(ta)

SAMPLE = (ROOT / "examples" / "trace-audit" / "sample-trace.otlp.json").read_text(encoding="utf-8")
WF = ROOT / ".github" / "workflows" / "trace-audit.yml"
FORM = ROOT / ".github" / "ISSUE_TEMPLATE" / "trace-audit.yml"
TICK = chr(96)


def body(trace: str, fmt: str = "OpenTelemetry OTLP/JSON (default)") -> str:
    return f"### Trace format\n\n{fmt}\n\n### Trace\n\n{trace}\n\n### Privacy\n\n- [X] I understand this issue is public\n"


EVENTS_RECORD = {
    "agent": "demo", "probe": "p1", "rep": 0, "input": "Refund order 7",
    "trace": [{"kind": "tool", "name": "lookup_order", "data": {"args": {"id": 7}, "result": {"ok": True}}}],
    "output": {"final": "Order 7 is not refundable."},
}


# --- reading the form ----------------------------------------------------------------------------------------------

def test_parse_form_reads_the_known_sections():
    f = ta.parse_form(body('{"a": 1}'))
    assert f["Trace"] == '{"a": 1}'
    assert f["Trace format"].startswith("OpenTelemetry")
    assert "Privacy" in f


def test_a_heading_inside_the_trace_does_not_split_it():
    f = ta.parse_form(body('{"a": "x"}\n### Something else\n{"b": 2}'))
    assert "### Something else" in f["Trace"]


def test_no_response_is_empty_and_crlf_is_fine():
    f = ta.parse_form("### Trace\r\n\r\n_No response_\r\n")
    assert f["Trace"] == ""


@pytest.mark.parametrize("value,want", [
    ("OpenTelemetry OTLP/JSON (default)", "otlp"),
    ("Native log (dialect: events)", "events"),
    ("Native log (dialect: n8n)", "n8n"),
    ("Native log (dialect: file:evil.py)", "otlp"),  # code-running dialects are never accepted
    ("dialect: nope", "otlp"),
    ("", "otlp"),
])
def test_choose_format_is_an_allow_list(value, want):
    assert ta.choose_format(value) == want


def test_strip_fence():
    assert ta.strip_fence('~~~json\n{"a": 1}\n~~~') == '{"a": 1}'
    assert ta.strip_fence("Here it is:\n" + TICK * 3 + 'json\n{"a": 1}\n' + TICK * 3) == '{"a": 1}'
    assert ta.strip_fence('{"a": 1}') == '{"a": 1}'


# --- attachments ---------------------------------------------------------------------------------------------------

GOOD_URL = "https://github.com/user-attachments/files/123456/trace.json"


def test_attachment_link_is_recognised_only_for_github_attachments():
    assert ta.attachment_url(f"[trace.json]({GOOD_URL})") == GOOD_URL
    assert ta.attachment_url("[x](https://example.com/user-attachments/files/1/trace.json)") is None
    assert ta.attachment_url("[x](http://github.com/user-attachments/files/1/trace.json)") is None
    assert ta.attachment_url(f"[a]({GOOD_URL}) [b](https://github.com/user-attachments/files/9/other.json)") is None  # two files: ambiguous
    assert ta.attachment_url('{"resourceSpans": []}') is None


def test_get_trace_text_uses_the_injected_fetcher_for_attachments():
    seen = []
    text = ta.get_trace_text({"Trace": f"[trace.json]({GOOD_URL})"}, fetch=lambda u: seen.append(u) or '{"resourceSpans": []}')
    assert seen == [GOOD_URL] and text == '{"resourceSpans": []}'


def test_fetch_refuses_other_urls_without_a_request(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("no request may be made")

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", boom)
    with pytest.raises(ta.AuditError):
        ta.fetch_attachment("https://example.com/a.json")
    with pytest.raises(ta.AuditError):
        ta.fetch_attachment("http://github.com/user-attachments/files/1/a.json")


def test_redirects_to_other_hosts_are_refused():
    h = ta._HostCheckedRedirects()
    req = urllib.request.Request(GOOD_URL)
    with pytest.raises(urllib.error.URLError):
        h.redirect_request(req, None, 302, "Found", {}, "https://evil.example/x.json")
    with pytest.raises(urllib.error.URLError):
        h.redirect_request(req, None, 302, "Found", {}, "http://objects.githubusercontent.com/x.json")
    assert h.redirect_request(req, None, 302, "Found", {}, "https://objects.githubusercontent.com/x.json") is not None


def test_fetch_size_cap(monkeypatch):
    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            return b"x" * n

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", lambda self, *a, **k: Resp())
    with pytest.raises(ta.AuditError, match="larger than"):
        ta.fetch_attachment(GOOD_URL)


def test_empty_and_oversized_paste_are_refused():
    with pytest.raises(ta.AuditError, match="empty"):
        ta.get_trace_text({"Trace": ""})
    with pytest.raises(ta.AuditError, match="too large"):
        ta.get_trace_text({"Trace": "x" * (ta.MAX_PASTED_CHARS + 1)})


# --- parsing -------------------------------------------------------------------------------------------------------

def test_parse_documents_accepts_one_object_an_array_and_json_lines():
    assert ta.parse_documents('{"a": 1}') == [{"a": 1}]
    assert ta.parse_documents('[{"a": 1}, {"b": 2}]') == [{"a": 1}, {"b": 2}]
    assert ta.parse_documents('{"a": 1}\n\n{"b": 2}\n') == [{"a": 1}, {"b": 2}]
    assert ta.parse_documents("\ufeff" + '{"a": 1}') == [{"a": 1}]


@pytest.mark.parametrize("text,match", [
    ("", "empty"),
    ("{not json", "not valid JSON"),
    ('{"a": 1}\nnot json', "line 2"),
    ("[1, 2]", "JSON object"),
    ('"just a string"', "JSON object"),
    ("[]", "no JSON objects"),
])
def test_parse_documents_errors_are_helpful(text, match):
    with pytest.raises(ta.AuditError, match=match):
        ta.parse_documents(text)


def test_too_many_traces_and_deep_nesting_are_refused():
    with pytest.raises(ta.AuditError, match="more than"):
        ta.parse_documents("\n".join(["{}"] * (ta.MAX_TRACES + 1)))
    with pytest.raises(ta.AuditError):
        ta.parse_documents("[" * 200_000)


def test_shape_checks():
    ta.check_shape([{"resourceSpans": []}], "otlp")
    with pytest.raises(ta.AuditError, match="resourceSpans"):
        ta.check_shape([{"spans": []}], "otlp")
    with pytest.raises(ta.AuditError, match="trace list"):
        ta.check_shape([{"trace": "x"}], "events")


# --- showing input safely ------------------------------------------------------------------------------------------

def test_code_span_neutralises_markup_mentions_and_tables():
    out = ta.code("@octocat\n[x](https://evil.example) ![i](https://evil.example/p.png) <img src=x> a|b " + TICK + " tick")
    assert out.startswith(TICK) and out.endswith(TICK) and "\n" not in out
    assert out.count(TICK) == 2 and "|" not in out


def test_evidence_text_from_the_trace_only_appears_inside_code_spans():
    evil = "@octocat [click](https://evil.example/x) ![p](https://evil.example/p.png) <img src=x onerror=1> #123"
    doc = {"tool": {"version": "9.9.9"}, "results": [
        {"id": "T1-018", "status": "fail", "detail": evil, "title": evil},
        {"id": "T1-004", "status": "pass", "detail": evil, "title": evil},
        {"id": "T2-001", "status": "n/a", "detail": evil},
        {"id": "not an id\n@octocat", "status": "fail", "detail": "x"},  # dropped: not a catalogue-style id
    ]}
    text = ta.render_report(doc, "otlp", 1)
    outside = re.sub(r"\x60[^\x60\n]*\x60", "", text)
    for bad in ("@octocat", "evil.example/x", "evil.example/p.png", "<img", "#123"):
        assert bad not in outside, bad
    assert "not an id" not in text


def test_report_states_no_total_and_uses_neither_banned_word():
    text = ta.audit_body(body(SAMPLE))
    assert not re.search(r"(?i)synthetic|fork", text)
    assert not re.search(r"(?i)\b\d+\s+(?:tests|checks)\b", text)


# --- end to end ----------------------------------------------------------------------------------------------------

def test_sample_trace_gets_a_report_with_failures_links_and_the_local_footer():
    text = ta.audit_body(body(SAMPLE))
    assert text.startswith(ta.MARKER)
    assert "### Failed" in text
    assert "[T1-018](https://github.com/srpadmanabhuni/agentest/blob/main/docs/tests/T1-018.md)" in text
    assert "<summary>Passed (" in text and "n/a (" in text
    assert "pip install agentest-ai" in text and "agentest std run --otlp trace.json --format md" in text
    assert "public in this issue" in text
    assert len(text) < ta.MAX_COMMENT_CHARS


def test_a_fenced_paste_and_a_json_lines_paste_work():
    fenced = ta.audit_body(body(TICK * 3 + "json\n" + SAMPLE + "\n" + TICK * 3))
    assert "### Failed" in fenced and "could not audit" not in fenced
    two = ta.audit_body(body(SAMPLE + "\n" + SAMPLE))
    assert "Judged 2 traces" in two


def test_native_log_with_a_built_in_dialect():
    text = ta.audit_body(body(json.dumps(EVENTS_RECORD), "Native log (dialect: events)"))
    assert "could not audit" not in text
    assert "agentest std import log.jsonl --map map.json" in text and '"dialect": "events"' in text


@pytest.mark.parametrize("trace,why", [
    ("{not json", "not valid JSON"),
    ('{"hello": "world"}', "resourceSpans"),
    ("", "empty"),
    ("[1, 2, 3]", "JSON object"),
])
def test_bad_input_gets_a_helpful_comment_not_a_crash(trace, why):
    text = ta.audit_body(body(trace))
    assert text.startswith(ta.MARKER) and "I could not audit this trace" in text and why in text
    assert "pip install agentest-ai" in text and "public in this issue" in text


def test_a_body_that_is_not_the_form_gets_a_pointer_to_the_form():
    assert "Audit my agent trace" in ta.audit_body("just some text")
    assert "Audit my agent trace" in ta.audit_body("")


def test_an_otlp_export_that_agentest_cannot_read_is_reported_without_a_traceback():
    broken = json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": [{"name": 1, "attributes": "nope"}]}]}]})
    text = ta.audit_body(body(broken))
    assert text.startswith(ta.MARKER)
    assert "Traceback" not in text


def test_a_timeout_becomes_a_comment(monkeypatch):
    def slow(*a, **k):
        raise subprocess.TimeoutExpired(cmd="agentest", timeout=1)

    monkeypatch.setattr(ta.subprocess, "run", slow)
    text = ta.audit_body(body(SAMPLE))
    assert "did not finish within" in text


def test_an_unexpected_error_becomes_a_generic_comment(monkeypatch):
    monkeypatch.setattr(ta, "run_agentest", lambda *a, **k: 1 / 0)
    text = ta.audit_body(body(SAMPLE))
    assert "Something unexpected" in text and "ZeroDivisionError" not in text


def test_child_environment_carries_no_tokens(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    monkeypatch.setenv("ACTIONS_RUNTIME_TOKEN", "secret")
    env = ta._child_env()
    assert "GITHUB_TOKEN" not in env and "ACTIONS_RUNTIME_TOKEN" not in env


def test_huge_reports_are_shortened_to_fit_a_comment():
    results = [{"id": f"T9-{i:03d}", "status": "n/a", "detail": f"reason {i} " + "x" * 190} for i in range(1, 400)]
    text = ta.render_report({"tool": {"version": "1.0"}, "results": results}, "otlp", 1)
    assert len(text) <= ta.MAX_COMMENT_CHARS and "### Run this locally" in text


def test_main_reads_the_event_file_and_writes_the_comment(tmp_path):
    ev = tmp_path / "event.json"
    ev.write_text(json.dumps({"issue": {"body": body(SAMPLE)}}), encoding="utf-8")
    out = tmp_path / "report" / "report.md"  # the folder does not exist yet, as in the workflow
    assert ta.main(["--event", str(ev), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith(ta.MARKER)


# --- the workflow and the form -------------------------------------------------------------------------------------

def _wf() -> dict:
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def test_workflow_triggers_only_on_issue_open_and_edit_with_minimal_permissions():
    doc = _wf()
    on = doc.get("on") or doc.get(True)
    assert on == {"issues": {"types": ["opened", "edited"]}}
    assert doc["permissions"] == {"contents": "read"}
    text = "\n".join(ln for ln in WF.read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("#"))
    assert "pull_request_target" not in text and "secrets." not in text
    assert doc["jobs"]["audit"]["permissions"] == {"contents": "read"}
    assert doc["jobs"]["comment"]["permissions"] == {"contents": "read", "issues": "write"}
    assert "'trace-audit'" in doc["jobs"]["audit"]["if"]
    assert doc["jobs"]["comment"]["needs"] == "audit"


def test_workflow_never_puts_issue_text_in_a_command_and_pins_every_action():
    doc = _wf()
    expr = "$" + "{{"
    for name, job in doc["jobs"].items():
        for step in job["steps"]:
            run = step.get("run", "")
            assert expr not in run, (name, run)  # no expression, so no issue text, inside a shell command
            assert "github.event.issue" not in run
            uses = step.get("uses")
            if uses:
                assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", uses), uses
    audit_steps = doc["jobs"]["audit"]["steps"]
    assert all(s.get("with", {}).get("persist-credentials") is False for s in audit_steps if str(s.get("uses", "")).startswith("actions/checkout"))
    assert not any("actions/checkout" in str(s.get("uses", "")) for s in doc["jobs"]["comment"]["steps"])  # the writing job never checks out code
    assert not any("env" in s for j in doc["jobs"].values() for s in j["steps"])  # nothing is passed through the environment


def test_issue_form_matches_what_the_script_reads():
    form = yaml.safe_load(FORM.read_text(encoding="utf-8"))
    assert form["name"] == "Audit my agent trace"
    assert form["labels"] == ["trace-audit"]
    labels = [b["attributes"]["label"] for b in form["body"] if b["type"] != "markdown"]
    assert set(labels) == set(ta.LABELS)
    dropdown = next(b for b in form["body"] if b["type"] == "dropdown")
    assert {ta.choose_format(o) for o in dropdown["attributes"]["options"]} == {"otlp", *ta.NATIVE_DIALECTS}
    text = form["body"][0]["attributes"]["value"]
    assert "public" in text and "trace-audit.html" in text


def test_the_label_is_listed_for_triage():
    assert "trace-audit" in (ROOT / ".github" / "labels.yml").read_text(encoding="utf-8")


def test_bundled_sample_is_a_valid_otlp_export():
    docs = ta.parse_documents(SAMPLE)
    ta.check_shape(docs, "otlp")


def test_native_sample_log_audits_without_an_error():
    sample = (ROOT / "examples" / "trace-audit" / "sample-native-log.jsonl").read_text(encoding="utf-8")
    text = ta.audit_body(body(sample, "Native log (dialect: events)"))
    assert "could not audit" not in text and "### Failed" in text


def test_docs_page_site_page_and_readme_link_exist():
    md = (ROOT / "docs" / "TRACE-AUDIT.md").read_text(encoding="utf-8")
    html = (ROOT / "site" / "trace-audit.html").read_text(encoding="utf-8")
    assert md.startswith("# Free agent trace audit: paste a trace, get a report")
    assert "<title>Free agent trace audit: paste a trace, get a report" in html
    assert "trace-audit.html" in (ROOT / "site" / "sitemap.xml").read_text(encoding="utf-8")
    assert "docs/TRACE-AUDIT.md" in (ROOT / "README.md").read_text(encoding="utf-8")
    for text in (md, html):
        assert "public" in text and "pip install agentest-ai" in text
        assert not re.search(r"(?i)synthetic|fork", text)
