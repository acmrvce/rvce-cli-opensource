"""Tests for timetable CSV parsing and iCalendar export."""

# Tested coverage by category:
# Parsing:
# - test_parse_time: accepts "9:30", "09:30", "00:00", "23:59".
# - test_parse_time_rejects_invalid_values: rejects malformed/out-of-range times.
# - test_parse_date_accepts_valid_dates: accepts canonical dates and leap years.
# - test_parse_date_rejects_invalid_dates: rejects format, impossible-day,
#   and century leap-day cases.
#
# CSV:
# - test_read_timetable_normalizes_valid_csv: validates UTF-8/BOM,
#   whitespace, blanks, and Unicode.
# - test_read_timetable_accepts_weekday_aliases: maps abbreviations and
#   full names to weekdays.
# - test_read_timetable_requires_headers: rejects missing required columns.
# - test_read_timetable_rejects_empty_or_ambiguous_files: rejects empty,
#   duplicate-header, and header-only CSVs.
# - test_read_timetable_rejects_invalid_rows: rejects invalid fields,
#   durations, and short/extra columns.
# - test_read_timetable_rejects_non_utf8_data: rejects invalid UTF-8 and UTF-16.
#
# Calendar dates/ICS:
# - test_first_date_on_or_after_handles_calendar_boundaries: tests leap-day
#   and rollover boundaries.
# - test_maximum_date_has_no_weekday_overflow: verifies offsets stay within date.max.
# - test_build_timetable_ics_preserves_event_details_and_recurrence: checks
#   IST events, UIDs, details, and cutoff.
# - test_build_timetable_ics_respects_one_day_range: checks one-day event selection.
# - test_build_timetable_ics_rejects_invalid_ranges: rejects reversed and
#   overflow-safe ranges.
#
# CLI/file safety:
# - test_cli_writes_output: checks default/custom calendar output.
# - test_cli_requires_csv_and_dates: checks missing required arguments.
# - test_cli_rejects_invalid_dates_and_ranges: checks malformed, reversed,
#   and overflow-safe dates.
# - test_cli_accepts_maximum_until_date: checks generation at MAX_UNTIL_DATE.
# - test_cli_reports_input_errors: checks missing, malformed, and
#   invalid-encoding input.
# - test_cli_handles_existing_output: checks protection and --force replacement.
# - test_cli_rejects_input_output_collision: prevents CSV overwrite.
# - test_cli_reports_output_write_error: checks write failures.
# - test_cli_cleans_up_after_partial_write: checks temp cleanup and
#   existing-file preservation.
# - test_cli_help_documents_finite_recurrence: checks finite recurrence help text.

from datetime import date, datetime, time, timezone
from pathlib import Path

import pytest
from icalendar import Calendar
from typer.testing import CliRunner

from rvce_cli.commands import timetable as timetable_command
from rvce_cli.commands.timetable import (
    MAX_UNTIL_DATE,
    ClassSession,
    _parse_date,
    _parse_time,
    build_timetable_ics,
    first_date_on_or_after,
    read_timetable,
)
from rvce_cli.main import app


CSV_HEADER = "day,start,end,subject,room\n"


def _write_csv(
    tmp_path: Path, contents: str | bytes, *, encoding: str = "utf-8"
) -> Path:
    path = tmp_path / "classes.csv"
    if isinstance(contents, bytes):
        path.write_bytes(contents)
    else:
        path.write_text(contents, encoding=encoding)
    return path


def _write_classes(tmp_path: Path, row: str = "Mon,9:00,10:00,Math,A101") -> Path:
    return _write_csv(tmp_path, f"{CSV_HEADER}{row}\n")


def _invoke(
    csv_path: Path,
    *options: str,
    from_date: str = "2024-01-01",
    until_date: str = "2024-01-31",
):
    return CliRunner().invoke(
        app,
        [
            "timetable",
            str(csv_path),
            "--from",
            from_date,
            "--until",
            until_date,
            *options,
        ],
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("9:30", time(9, 30)),
        ("09:30", time(9, 30)),
        ("00:00", time(0, 0)),
        ("23:59", time(23, 59)),
    ],
)
def test_parse_time(value, expected):
    """Accept H:MM and HH:MM, including the first and last minute of a day."""
    assert _parse_time(value, "start", 2) == expected


@pytest.mark.parametrize(
    "value",
    ["9:3", "09:030", "24:00", "12:60", "6:60", "6:61", "not-a-time"],
)
def test_parse_time_rejects_invalid_values(value):
    """Reject malformed strings and clock values outside the 24-hour range."""
    with pytest.raises(ValueError, match="valid 24-hour time"):
        _parse_time(value, "start", 2)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2024-06-15", date(2024, 6, 15)),
        ("2024-02-29", date(2024, 2, 29)),
        ("2000-02-29", date(2000, 2, 29)),
    ],
)
def test_parse_date_accepts_valid_dates(value, expected):
    """Accept canonical dates, including leap days in leap years."""
    assert _parse_date(value, "--from") == expected


@pytest.mark.parametrize(
    "value",
    [
        "2024/02/29",
        "2024-2-29",
        "2024-02-9",
        "2024-02-30",
        "2025-02-29",
        "1900-02-29",
        "2100-02-29",
        "not-a-date",
    ],
)
def test_parse_date_rejects_invalid_dates(value):
    """Reject noncanonical dates, impossible days, and non-leap century years."""
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        _parse_date(value, "--from")


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_read_timetable_normalizes_valid_csv(tmp_path, encoding):
    """Read UTF-8 with or without a BOM; trim fields and skip blank rows."""
    path = _write_csv(
        tmp_path,
        CSV_HEADER + " Mon ,9:30,10:30, Matématika , A101 \n" + ",,,,\n",
        encoding=encoding,
    )

    assert read_timetable(path) == [
        ClassSession(0, time(9, 30), time(10, 30), "Matématika", "A101")
    ]


@pytest.mark.parametrize(
    ("day", "weekday"),
    [
        ("MON", 0),
        ("Monday", 0),
        ("tue", 1),
        ("TUESDAY", 1),
        ("Wed", 2),
        ("wednesday", 2),
        ("THU", 3),
        ("Thursday", 3),
        ("fri", 4),
        ("FRIDAY", 4),
        ("Sat", 5),
        ("saturday", 5),
        ("SUN", 6),
        ("Sunday", 6),
    ],
)
def test_read_timetable_accepts_weekday_aliases(tmp_path, day, weekday):
    """Map every weekday abbreviation and full name to Monday-zero numbering."""
    path = _write_classes(tmp_path, f"{day},9:00,10:00,Math,A101")

    assert read_timetable(path)[0].weekday == weekday


@pytest.mark.parametrize("missing", ["day", "start", "end", "subject", "room"])
def test_read_timetable_requires_headers(tmp_path, missing):
    """Reject a CSV missing any one of the five required columns."""
    columns = ("day", "start", "end", "subject", "room")
    headers = [name for name in columns if name != missing]
    path = _write_csv(tmp_path, ",".join(headers) + "\n")

    with pytest.raises(ValueError, match=f"missing required columns: {missing}"):
        read_timetable(path)


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        ("", "CSV is empty"),
        ("day,start,end,subject,room,room\n", "duplicate column names"),
        (CSV_HEADER, "no class entries"),
    ],
)
def test_read_timetable_rejects_empty_or_ambiguous_files(tmp_path, contents, message):
    """Reject empty files, duplicate headers, and files with no class rows."""
    with pytest.raises(ValueError, match=message):
        read_timetable(_write_csv(tmp_path, contents))


@pytest.mark.parametrize(
    ("row", "message"),
    [
        ("Funday,9:00,10:00,Math,A101", "invalid day 'Funday'"),
        ("Mon,,10:00,Math,A101", "start must be a valid 24-hour time"),
        ("Mon,9:00,,Math,A101", "end must be a valid 24-hour time"),
        ("Mon,9:3,10:00,Math,A101", "start must be a valid 24-hour time"),
        ("Mon,9:00,9:3,Math,A101", "end must be a valid 24-hour time"),
        ("Mon,9:00,9:00,Math,A101", "end time must be after start time"),
        ("Mon,23:30,00:30,Math,A101", "end time must be after start time"),
        ("Mon,9:00,10:00,   ,A101", "subject and room are required"),
        ("Mon,9:00,10:00,Math,   ", "subject and room are required"),
        ("Mon,9:00,10:00,Math,A101,extra", "too many columns"),
        ("Mon,9:00,10:00,Math", "subject and room are required"),
    ],
)
def test_read_timetable_rejects_invalid_rows(tmp_path, row, message):
    """Reject invalid days, times, durations, required text, and extra cells."""
    path = _write_classes(tmp_path, row)

    with pytest.raises(ValueError, match=message):
        read_timetable(path)


@pytest.mark.parametrize(
    "contents",
    [
        b"day,start,end,subject,room\nMon,9:00,10:00,\xff,A101\n",
        (CSV_HEADER + "Mon,9:00,10:00,Mathé,A101\n").encode("utf-16"),
    ],
    ids=["invalid-utf8-byte", "utf16"],
)
def test_read_timetable_rejects_non_utf8_data(tmp_path, contents):
    """Accept only UTF-8 input; do not guess or silently convert other encodings."""
    with pytest.raises(UnicodeDecodeError):
        read_timetable(_write_csv(tmp_path, contents))


@pytest.mark.parametrize(
    ("start", "weekday", "expected"),
    [
        (date(2024, 2, 28), 2, date(2024, 2, 28)),
        (date(2024, 2, 28), 3, date(2024, 2, 29)),
        (date(2025, 2, 28), 5, date(2025, 3, 1)),
        (date(2024, 12, 31), 2, date(2025, 1, 1)),
        (date(2024, 1, 2), 0, date(2024, 1, 8)),
    ],
)
def test_first_date_on_or_after_handles_calendar_boundaries(start, weekday, expected):
    """Find the first matching weekday across leap days and calendar rollovers."""
    assert first_date_on_or_after(weekday, start) == expected


@pytest.mark.parametrize("weekday", range(7))
def test_maximum_date_has_no_weekday_overflow(weekday):
    """Keep every weekday offset within date.max at the latest supported date."""
    assert first_date_on_or_after(weekday, MAX_UNTIL_DATE) <= date.max


def test_build_timetable_ics_preserves_event_details_and_recurrence():
    """Create separate IST events with correct details and a UTC recurrence cutoff."""
    classes = [
        ClassSession(0, time(9, 30), time(10, 30), "Math", "A101"),
        ClassSession(1, time(11, 0), time(12, 0), "Art", "B202"),
    ]
    events = Calendar.from_ical(
        build_timetable_ics(classes, date(2024, 1, 1), date(2024, 1, 15))
    ).walk("VEVENT")

    assert len(events) == 2
    monday, tuesday = sorted(events, key=lambda event: event["DTSTART"].dt)
    assert str(monday["SUMMARY"]) == "Math"
    assert str(monday["LOCATION"]) == "A101"
    assert monday["DTSTART"].params["TZID"] == "Asia/Kolkata"
    assert monday["DTSTART"].dt.replace(tzinfo=None) == datetime(2024, 1, 1, 9, 30)
    assert monday["DTEND"].dt.replace(tzinfo=None) == datetime(2024, 1, 1, 10, 30)
    assert monday["RRULE"]["FREQ"] == ["WEEKLY"]
    assert monday["RRULE"]["UNTIL"][0] == datetime(
        2024, 1, 15, 18, 29, 59, tzinfo=timezone.utc
    )
    assert tuesday["DTSTART"].dt.date() == date(2024, 1, 2)
    assert len({str(event["UID"]) for event in events}) == 2


def test_build_timetable_ics_respects_one_day_range():
    """Include classes on the sole requested date and skip later first occurrences."""
    classes = [
        ClassSession(0, time(9, 0), time(10, 0), "Math", "A101"),
        ClassSession(1, time(11, 0), time(12, 0), "Art", "B202"),
    ]

    events = Calendar.from_ical(
        build_timetable_ics(classes, date(2024, 1, 2), date(2024, 1, 2))
    ).walk("VEVENT")

    assert len(events) == 1
    assert str(events[0]["SUMMARY"]) == "Art"
    assert events[0]["DTSTART"].dt.date() == date(2024, 1, 2)


@pytest.mark.parametrize(
    ("start", "until", "message"),
    [
        (date(2024, 1, 2), date(2024, 1, 1), "on or after"),
        (MAX_UNTIL_DATE, date.max, MAX_UNTIL_DATE.isoformat()),
    ],
)
def test_build_timetable_ics_rejects_invalid_ranges(start, until, message):
    """Enforce date-range validation even when ICS generation is called directly."""
    with pytest.raises(ValueError, match=message):
        build_timetable_ics([], start, until)


@pytest.mark.parametrize("custom_output", [False, True], ids=["default", "custom"])
def test_cli_writes_output(tmp_path, monkeypatch, custom_output):
    """Write a readable calendar to either the default or explicitly chosen path."""
    csv_path = _write_classes(tmp_path)
    if custom_output:
        output = tmp_path / "calendar.ics"
        options = ("--output", str(output))
    else:
        monkeypatch.chdir(tmp_path)
        output = tmp_path / "timetable.ics"
        options = ()

    result = _invoke(csv_path, *options)

    assert result.exit_code == 0
    assert f"Wrote {output.name if not custom_output else output}" in result.output
    assert Calendar.from_ical(output.read_bytes()).walk("VEVENT")


@pytest.mark.parametrize(
    "arguments",
    [
        ["timetable"],
        ["timetable", "classes.csv", "--until", "2024-01-31"],
        ["timetable", "classes.csv", "--from", "2024-01-01"],
        ["timetable", "--from", "2024-01-01", "--until", "2024-01-31"],
    ],
    ids=["all-missing", "missing-from", "missing-until", "missing-csv"],
)
def test_cli_requires_csv_and_dates(arguments):
    """Show usage when the CSV path or either required date option is missing."""
    result = CliRunner().invoke(app, arguments)

    assert result.exit_code != 0
    assert "Usage:" in result.output


@pytest.mark.parametrize(
    ("start", "until", "message"),
    [
        ("bad-date", "2024-01-31", "--from"),
        ("2024-01-01", "bad-date", "--until"),
        ("2024-01-02", "2024-01-01", "on or after"),
        ("9999-12-25", "9999-12-26", MAX_UNTIL_DATE.isoformat()),
    ],
)
def test_cli_rejects_invalid_dates_and_ranges(tmp_path, start, until, message):
    """Report malformed dates, reversed ranges, and dates past the safe limit."""
    result = _invoke(tmp_path / "missing.csv", from_date=start, until_date=until)

    assert result.exit_code == 1
    assert message in result.output
    assert "Traceback" not in result.output


def test_cli_accepts_maximum_until_date(tmp_path):
    """Successfully write a class on the latest supported recurrence date."""
    csv_path = _write_classes(tmp_path, "Sat,9:00,10:00,Math,A101")
    output = tmp_path / "calendar.ics"

    result = _invoke(
        csv_path,
        "--output",
        str(output),
        from_date=MAX_UNTIL_DATE.isoformat(),
        until_date=MAX_UNTIL_DATE.isoformat(),
    )

    assert result.exit_code == 0
    event = Calendar.from_ical(output.read_bytes()).walk("VEVENT")[0]
    assert event["DTSTART"].dt.date() == MAX_UNTIL_DATE


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        ("missing", "No such file or directory"),
        ("bad-row", "CSV row 2"),
        ("invalid-utf8", "utf-8"),
    ],
)
def test_cli_reports_input_errors(tmp_path, kind, message):
    """Fail clearly for missing, malformed, or invalid-encoding input without output."""
    path = tmp_path / "classes.csv"
    if kind == "bad-row":
        _write_classes(tmp_path, "Mon,9:3,10:00,Math,A101")
    elif kind == "invalid-utf8":
        _write_csv(
            tmp_path,
            CSV_HEADER.encode() + b"Mon,9:00,10:00,\xff,A101\n",
        )
    output = tmp_path / "calendar.ics"

    result = _invoke(path, "--output", str(output))

    assert result.exit_code == 1
    assert message in result.output
    assert "Traceback" not in result.output
    assert not output.exists()


@pytest.mark.parametrize("force", [False, True], ids=["no-force", "force"])
def test_cli_handles_existing_output(tmp_path, force):
    """Protect existing output by default and replace it only when forced."""
    csv_path = _write_classes(tmp_path)
    output = tmp_path / "calendar.ics"
    old_contents = b"existing calendar"
    output.write_bytes(old_contents)
    options = ("--output", str(output), *(("--force",) if force else ()))

    result = _invoke(csv_path, *options)

    if force:
        assert result.exit_code == 0
        assert Calendar.from_ical(output.read_bytes()).walk("VEVENT")
    else:
        assert result.exit_code == 1
        assert "--force" in result.output
        assert output.read_bytes() == old_contents


def test_cli_rejects_input_output_collision(tmp_path):
    """Never overwrite the input CSV, even when --force is provided."""
    csv_path = _write_classes(tmp_path)
    original = csv_path.read_bytes()

    result = _invoke(csv_path, "--output", str(csv_path), "--force")

    assert result.exit_code == 1
    assert "same as the input CSV" in result.output
    assert csv_path.read_bytes() == original


def test_cli_reports_output_write_error(tmp_path):
    """Report a missing output directory as a CLI error instead of a traceback."""
    csv_path = _write_classes(tmp_path)
    output = tmp_path / "missing-parent" / "calendar.ics"

    result = _invoke(csv_path, "--output", str(output))

    assert result.exit_code == 1
    assert "Could not write" in result.output
    assert "Traceback" not in result.output


@pytest.mark.parametrize("force", [False, True], ids=["new-file", "overwrite"])
def test_cli_cleans_up_after_partial_write(tmp_path, monkeypatch, force):
    """Remove partial temporary output and preserve any prior calendar on failure."""
    csv_path = _write_classes(tmp_path)
    output = tmp_path / "calendar.ics"
    original = b"old calendar"
    if force:
        output.write_bytes(original)
    original_temp_file = timetable_command.tempfile.NamedTemporaryFile

    class PartialWrite:
        def __init__(self, *args, **kwargs):
            self.file = original_temp_file(*args, **kwargs)
            self.name = self.file.name

        def __enter__(self):
            return self

        def __exit__(self, *exc_info):
            self.file.close()

        def write(self, data):
            self.file.write(data[:10])
            raise OSError("simulated disk full")

    monkeypatch.setattr(timetable_command.tempfile, "NamedTemporaryFile", PartialWrite)
    options = ("--output", str(output), *(("--force",) if force else ()))

    result = _invoke(csv_path, *options)

    assert result.exit_code == 1
    assert "simulated disk full" in result.output
    assert not list(tmp_path.glob(".calendar.ics.*.tmp"))
    if force:
        assert output.read_bytes() == original
    else:
        assert not output.exists()


def test_cli_help_documents_finite_recurrence():
    """Tell CLI users the final supported date and that forever is unavailable."""
    result = CliRunner().invoke(app, ["timetable", "--help"])

    assert result.exit_code == 0
    assert MAX_UNTIL_DATE.isoformat() in result.output
    assert "forever is not supported" in result.output
