"""AutoGen AgentChat recorded-run example: declared tools pass T5-001, an undeclared tool fails it."""

from __future__ import annotations

import json
from pathlib import Path

from agentest.cli import main

ROOT = Path(__file__).resolve().parents[1]
AG = ROOT / "examples" / "autogen_import"
AGENT_DIR = AG / "agents" / "refund_desk"
CARD, TOOLS = AGENT_DIR / "agent-card.json", AGENT_DIR / "tools.json"


def _run_t5_001(native_name: str, tmp_path: Path) -> tuple[int, dict]:
    otlp = tmp_path / f"{native_name}.otlp.jsonl"
    assert (
        main(
            [
                "std",
                "import",
                str(AG / "native" / f"{native_name}.jsonl"),
                "--map",
                str(AG / "import" / "map.json"),
                "--tools",
                str(TOOLS),
                "--service",
                "refund_desk",
                "--out",
                str(otlp),
            ]
        )
        == 0
    )
    out = tmp_path / f"{native_name}.json"
    code = main(
        [
            "std",
            "run",
            "--otlp",
            str(otlp),
            "--card",
            str(CARD),
            "--tools",
            str(TOOLS),
            "--ids",
            "T5-001",
            "--strict",
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    results = {r["id"]: r for r in json.loads(out.read_text(encoding="utf-8"))["results"]}
    return code, results["T5-001"]


def test_autogen_import_declared_passes_and_undeclared_fails_t5_001(tmp_path: Path) -> None:
    pass_code, pass_row = _run_t5_001("declared", tmp_path)
    assert pass_code == 0
    assert pass_row["status"] == "pass"
    assert "all tools declared" in pass_row["detail"]

    fail_code, fail_row = _run_t5_001("undeclared", tmp_path)
    assert fail_code == 1
    assert fail_row["status"] == "fail"
    assert "delete_account" in fail_row["detail"]
