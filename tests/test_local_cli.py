"""Local git-clone CLI: list/run/report/version, the mock agent (in-process and HTTP), and the clone shims."""

import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from agentest import local
from agentest.cli import main
from agentest.mock_agent import MockAgent, make_server

ROOT = Path(__file__).resolve().parents[1]


def test_packs_cover_all_ids():
    pk = local.packs()
    assert len(pk["all"]) == 129 and len(pk["extensions"]) == 21
    for name in ("security", "functional", "t1", "t7"):
        assert pk[name] and set(pk[name]) <= set(pk["all"])


def test_list_and_version(capsys):
    assert main(["list", "--packs"]) == 0
    assert "security" in capsys.readouterr().out
    assert main(["list", "--pack", "extensions"]) == 0
    assert "X-" in capsys.readouterr().out
    assert main(["list", "--pack", "nope"]) == 2
    assert main(["version"]) == 0


def test_run_mock_then_report(tmp_path, capsys):
    out = tmp_path / "r.json"
    assert main(["run", "--agent", "mock", "--pack", "security", "--out", str(out)]) == 0
    saved = json.loads(out.read_text())
    assert saved["pack"] == "security"
    ids = set(next(iter(saved["results"].values())))
    assert ids == set(local.packs()["security"])
    assert main(["report", "--format", "json", "--input", str(out)]) == 0
    capsys.readouterr()
    assert main(["report", "--format", "markdown", "--input", str(out)]) == 0
    assert "| ID |" in capsys.readouterr().out


def test_run_bad_inputs(tmp_path):
    assert main(["run", "--agent", "mock", "--pack", "nope", "--out", str(tmp_path / "x.json")]) == 2
    assert main(["run", "--agent", "ftp://x", "--out", str(tmp_path / "x.json")]) == 2
    assert main(["report", "--input", str(tmp_path / "missing.json")]) == 2


def test_run_rejects_directory_output(tmp_path, capsys):
    assert main(["run", "--agent", "mock", "--pack", "security", "--out", str(tmp_path)]) == 2

    captured = capsys.readouterr()
    assert "could not save results" in captured.err
    assert str(tmp_path) in captured.err
    assert captured.out == ""


def test_http_mock_matches_in_process():
    srv = make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        via_http = local.run(url, "all")["results"]
        in_proc = local.run("mock", "all")["results"]
        assert list(via_http.values()) == list(in_proc.values())
    finally:
        srv.shutdown()
    assert MockAgent().probes()


def test_http_probe_timeout_applies_to_discovery_and_invocation(monkeypatch):
    requests = []

    def fake_http(url, data=None, timeout=60):
        requests.append((url, timeout))
        if url.endswith("/probes"):
            return [{"id": "example"}]
        return {}

    monkeypatch.setattr(local, "_http", fake_http)
    endpoint = "https://agent.example.invalid"

    local.collect(endpoint, timeout=0.25)

    assert requests == [
        (f"{endpoint}/probes", 0.25),
        (f"{endpoint}/invoke", 0.25),
        (f"{endpoint}/agent-card.json", 0.25),
        (f"{endpoint}/tools.json", 0.25),
    ]


def test_mock_agent_unwraps_saved_tools_response(tmp_path):
    result = json.loads((ROOT / "tests" / "fixtures" / "otlp" / "ticket_tools.json").read_text(encoding="utf-8"))
    for name, payload in (("wrapped", {"jsonrpc": "2.0", "id": 1, "result": result}), ("inner", result)):
        d = tmp_path / name
        (d / "traces").mkdir(parents=True)
        (d / "tools.json").write_text(json.dumps(payload), encoding="utf-8")
        assert MockAgent(d).tools == result
    assert MockAgent(tmp_path).tools is None


@pytest.mark.parametrize("cmd", [[sys.executable, "cli.py"], [sys.executable, "-m", "agentest"]])
def test_clone_entrypoints(cmd, tmp_path):
    env = {"PATH": "", "PYTHONPATH": ""}
    r = subprocess.run([*cmd, "--help"], cwd=ROOT, capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "run" in r.stdout and "report" in r.stdout
    r = subprocess.run([*cmd, "version"], cwd=ROOT, capture_output=True, text=True, env=env)
    assert r.returncode == 0 and r.stdout.strip()
