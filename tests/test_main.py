import json
from unittest.mock import patch

import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.main import app


@pytest.fixture(autouse=True)
def isolated_cache_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("RVCE_CLI_CACHE_DIR", str(tmp_path / "cache"))


@pytest.mark.parametrize("command", ["attendance", "cgpa", "contests"])
def test_command_is_discovered(command):
    result = CliRunner().invoke(app, [command, "--help"])
    assert result.exit_code == 0


def test_top_level_help_lists_every_command():
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("attendance", "cgpa", "contests"):
        assert command in result.output


def test_no_args_shows_help():
    result = CliRunner().invoke(app, [])
    output = Text.from_ansi(result.output).plain
    assert "Usage:" in output
    assert "attendance" in output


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


def _mock_contests_response(connection, contests, *, status=200):
    response = connection.return_value.getresponse.return_value
    response.status = status
    payload = {"status": "OK", "result": contests}
    response.read.return_value = json.dumps(payload).encode()


@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_contests_cache_hit_updates_countdown(connection):
    now = 1735686000
    _mock_contests_response(
        connection,
        [
            {
                "phase": "BEFORE",
                "name": "Round 1",
                "startTimeSeconds": now + 3600,
                "durationSeconds": 7200,
            }
        ],
    )

    with patch("rvce_cli.commands.contests.time", return_value=now):
        first = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "80"}
        )
    assert first.exit_code == 0
    assert connection.return_value.request.call_count == 1
    assert "1h" in Text.from_ansi(first.output).plain

    with patch("rvce_cli.commands.contests.time", return_value=now + 600):
        second = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "80"}
        )
    assert second.exit_code == 0
    assert connection.return_value.request.call_count == 1
    plain = Text.from_ansi(second.output).plain
    assert "Round 1" in plain
    assert "50m" in plain


@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_contests_cache_expires_after_ttl(connection):
    now = 1735686000
    _mock_contests_response(
        connection,
        [
            {
                "phase": "BEFORE",
                "name": "Round 1",
                "startTimeSeconds": now + 7200,
                "durationSeconds": 7200,
            }
        ],
    )
    with patch("rvce_cli.commands.contests.time", return_value=now):
        first = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "80"}
        )
    assert first.exit_code == 0
    assert connection.return_value.request.call_count == 1

    _mock_contests_response(
        connection,
        [
            {
                "phase": "BEFORE",
                "name": "Round 2",
                "startTimeSeconds": now + 10800,
                "durationSeconds": 7200,
            }
        ],
    )
    with patch("rvce_cli.commands.contests.time", return_value=now + 1800):
        second = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "80"}
        )
    assert second.exit_code == 0
    assert connection.return_value.request.call_count == 2
    plain = Text.from_ansi(second.output).plain
    assert "Round 2" in plain
    assert "Round 1" not in plain


@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_contests_no_cache_bypasses_and_updates_cache(connection):
    now = 1735686000
    _mock_contests_response(
        connection,
        [
            {
                "phase": "BEFORE",
                "name": "Round 1",
                "startTimeSeconds": now + 3600,
                "durationSeconds": 7200,
            }
        ],
    )
    with patch("rvce_cli.commands.contests.time", return_value=now):
        first = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "80"}
        )
    assert first.exit_code == 0
    assert connection.return_value.request.call_count == 1

    _mock_contests_response(
        connection,
        [
            {
                "phase": "BEFORE",
                "name": "Round 2",
                "startTimeSeconds": now + 7200,
                "durationSeconds": 7200,
            }
        ],
    )
    with patch("rvce_cli.commands.contests.time", return_value=now + 60):
        bypassed = CliRunner().invoke(
            app, ["contests", "--upcoming", "--no-cache"], env={"COLUMNS": "80"}
        )
    assert bypassed.exit_code == 0
    assert connection.return_value.request.call_count == 2
    plain = Text.from_ansi(bypassed.output).plain
    assert "Round 2" in plain
    assert "Round 1" not in plain

    with patch("rvce_cli.commands.contests.time", return_value=now + 120):
        cached = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "80"}
        )
    assert cached.exit_code == 0
    assert connection.return_value.request.call_count == 2
    assert "Round 2" in Text.from_ansi(cached.output).plain


@pytest.mark.parametrize("failure_mode", ["timeout", "http_error", "invalid_json"])
@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_contests_failed_fetch_does_not_write_cache(connection, tmp_path, failure_mode):
    if failure_mode == "timeout":
        connection.return_value.request.side_effect = TimeoutError
    elif failure_mode == "http_error":
        _mock_contests_response(connection, [], status=503)
    else:
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b"{not json"

    result = CliRunner().invoke(app, ["contests", "--upcoming"])
    assert result.exit_code == 1
    cache_dir = tmp_path / "cache"
    assert not cache_dir.exists() or list(cache_dir.glob("*.json")) == []


@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_contests_unwritable_cache_dir_does_not_crash(
    connection, tmp_path, monkeypatch
):
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setenv("RVCE_CLI_CACHE_DIR", str(blocker / "cache"))

    now = 1735686000
    _mock_contests_response(
        connection,
        [
            {
                "phase": "BEFORE",
                "name": "Round 1",
                "startTimeSeconds": now + 3600,
                "durationSeconds": 7200,
            }
        ],
    )
    with patch("rvce_cli.commands.contests.time", return_value=now):
        result = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "80"}
        )

    assert result.exit_code == 0
    assert "Round 1" in Text.from_ansi(result.output).plain
