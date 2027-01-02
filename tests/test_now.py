"""Tests for current and next class lookup."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.commands import now as now_command
from rvce_cli.commands.timetable import read_timetable
from rvce_cli.main import app

CSV_HEADER = "day,start,end,subject,room\n"


@pytest.fixture
def timetable_file(tmp_path: Path) -> Path:
    file = tmp_path / "timetable.csv"
    # Deliberately unsorted; includes another weekday and full day name.
    file.write_text(
        CSV_HEADER
        + "Monday,11:00,12:00,Maths,A102\n"
        + "Tue,09:00,10:00,Physics,B101\n"
        + "Mon,09:00,10:00,DBMS,A101\n",
        encoding="utf-8",
    )
    return file


@pytest.mark.parametrize(
    ("current_time", "expected_now", "expected_next"),
    [
        ("2027-01-04T08:30", "No class yet", "DBMS, room A101 at 09:00"),
        (
            "2027-01-04T09:00",
            "DBMS, room A101 (ends in 60 min)",
            "Maths, room A102 at 11:00",
        ),
        (
            "2027-01-04T09:40",
            "DBMS, room A101 (ends in 20 min)",
            "Maths, room A102 at 11:00",
        ),
        (
            "2027-01-04T09:59:59",
            "DBMS, room A101 (ends in 1 min)",
            "Maths, room A102 at 11:00",
        ),
        ("2027-01-04T10:00", "Break", "Maths, room A102 at 11:00"),
        ("2027-01-04T10:30", "Break", "Maths, room A102 at 11:00"),
        (
            "2027-01-04T11:00",
            "Maths, room A102 (ends in 60 min)",
            "No more classes today",
        ),
        ("2027-01-04T12:00", "Classes finished for today", "No more classes today"),
        ("2027-01-06T09:40", "No classes today", "No more classes today"),
    ],
)
def test_class_status(timetable_file, current_time, expected_now, expected_next):
    classes = read_timetable(timetable_file)
    assert now_command.class_status(classes, datetime.fromisoformat(current_time)) == (
        expected_now,
        expected_next,
    )


def test_class_status_converts_aware_time_to_ist(timetable_file):
    classes = read_timetable(timetable_file)
    # Sunday UTC becomes Monday morning in Bengaluru.
    current_time = datetime(2027, 1, 3, 23, 30, tzinfo=timezone.utc)
    assert now_command.class_status(classes, current_time) == (
        "No class yet",
        "DBMS, room A101 at 09:00",
    )


def test_cli_now(timetable_file, monkeypatch):
    monkeypatch.setattr(now_command, "campus_now", lambda: datetime(2027, 1, 4, 9, 40))
    result = CliRunner().invoke(app, ["now", "--file", str(timetable_file)])
    assert result.exit_code == 0, result.output
    assert "Now:   DBMS, room A101 (ends in 20 min)" in result.output
    assert "Next:  Maths, room A102 at 11:00" in result.output


def test_cli_missing_file(tmp_path):
    result = CliRunner().invoke(app, ["now", "--file", str(tmp_path / "missing.csv")])
    assert result.exit_code == 1
    assert "Error:" in result.output
    assert "missing.csv" in result.output


@pytest.mark.parametrize(
    "invalid_row",
    [
        "Never,11:00,12:00,Maths,A102",
        "Mon,25:00,12:00,Maths,A102",
        "Mon,12:00,11:00,Maths,A102",
        "Mon,11:00,12:00,Maths",
        "Mon,11:00,12:00,Maths,A102,extra",
    ],
)
def test_cli_invalid_row(tmp_path, invalid_row):
    file = tmp_path / "invalid.csv"
    file.write_text(
        CSV_HEADER + "Mon,09:00,10:00,DBMS,A101\n" + invalid_row + "\n",
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["now", "--file", str(file)])
    assert result.exit_code == 1
    assert "Error:" in result.output
    assert "CSV row 3:" in result.output


def test_cli_missing_column(tmp_path):
    file = tmp_path / "invalid.csv"
    file.write_text("day,start,end,subject\nMon,09:00,10:00,DBMS\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["now", "--file", str(file)])
    assert result.exit_code == 1
    assert "missing required columns: room" in result.output


def test_cli_help():
    result = CliRunner().invoke(app, ["now", "--help"])
    assert result.exit_code == 0
    assert "--file" in Text.from_ansi(result.output).plain
