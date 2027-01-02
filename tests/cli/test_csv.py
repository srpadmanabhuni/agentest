import csv
import io

from agentest.cli import main
from agentest.standards import cli


def test_std_run_csv_preserves_agent_name_and_verdict_detail(monkeypatch, capsys):
    agent = "orders,west"
    detail = 'Expected "approved", got "pending"'
    results = {agent: {"T1-018": {"status": "fail", "detail": detail}}}
    monkeypatch.setattr(cli, "restrict_ids", lambda *_: results)

    assert main(["std", "run", "--agent", "a22", "--ids", "T1-018", "--format", "csv"]) == 0

    rows = list(csv.reader(io.StringIO(capsys.readouterr().out)))
    assert rows == [
        ["agent", "id", "status", "detail"],
        [agent, "T1-018", "fail", detail],
    ]
