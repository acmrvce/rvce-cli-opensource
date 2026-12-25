import json
from unittest.mock import patch

import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.main import app


@pytest.mark.parametrize("command", ["attendance", "cgpa", "contests"])
def test_command_is_discovered(command):
    result = CliRunner().invoke(app, [command, "--help"])
    assert result.exit_code == 0


def test_top_level_help_lists_every_command():
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("attendance", "cgpa", "contests"):
        assert command in result.output


@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_contests_upcoming(connection):
    now = 1735686000
    upcoming = {"phase": "BEFORE", "durationSeconds": 8100}
    contests = [
        {**upcoming, "name": "Later", "startTimeSeconds": now + 90000},
        {"phase": "FINISHED", "name": "Past"},
        {**upcoming, "name": "Stale", "startTimeSeconds": now},
        {**upcoming, "name": "Unscheduled"},
        {**upcoming, "name": "[red]First[/red]", "startTimeSeconds": now + 3600},
        {"phase": "CODING", "name": "Running"},
    ]
    response = connection.return_value.getresponse.return_value
    response.status = 200
    payload = {"status": "OK", "result": contests}
    response.read.return_value = json.dumps(payload).encode()

    with patch("rvce_cli.commands.contests.time", return_value=now) as clock:
        result = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "80"}
        )

    assert result.exit_code == 0
    clock.assert_called_once()
    connection.assert_called_once_with("codeforces.com", timeout=5)
    connection.return_value.request.assert_called_once_with("GET", "/api/contest.list")
    output = Text.from_ansi(result.output).plain
    assert output.index("[red]First[/red]") < output.index("Later")
    excluded = ("Running", "Past", "Stale", "Unscheduled")
    assert all(name not in output for name in excluded)
    assert "Start (IST)" in output and "01 Jan 2025, 05:30" in output
    assert "Duration" in output and "2h 15m" in output
    assert "Starts In" in output and "1d 1h" in output


@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_contests_timeout(connection):
    connection.return_value.request.side_effect = TimeoutError
    result = CliRunner().invoke(app, ["contests", "--upcoming"])
    assert result.exit_code == 1
    assert "timed out" in result.output
    connection.return_value.request.assert_called_once()
    connection.return_value.close.assert_called_once()
