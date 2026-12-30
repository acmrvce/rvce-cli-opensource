"""Export a weekly class timetable to an iCalendar file."""

import csv
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path  # Represents the CSV path and opens the input file.
from uuid import uuid4  # For generating unique IDs required for calendar events.
from zoneinfo import ZoneInfo  # Loads named timezone rules such as Asia/Kolkata.

import typer

from rvce_cli.core.formatting import fail

app = typer.Typer()
IST = ZoneInfo("Asia/Kolkata")
REQUIRED_COLUMNS = ("day", "start", "end", "subject", "room")
# Leave room for the weekday calculation to advance by up to six days.
MAX_UNTIL_DATE = date.max - timedelta(days=6)
WEEKDAYS = {
    "mon": 0,
    "monday": 0,
    "tue": 1,
    "tuesday": 1,
    "wed": 2,
    "wednesday": 2,
    "thu": 3,
    "thursday": 3,
    "fri": 4,
    "friday": 4,
    "sat": 5,
    "saturday": 5,
    "sun": 6,
    "sunday": 6,
}


@dataclass(frozen=True)
class ClassSession:
    """A single weekly class entry from the timetable CSV."""

    weekday: int
    start: time
    end: time
    subject: str
    room: str


def _parse_time(value: str | None, column: str, row_number: int) -> time:
    if value is None:
        raise ValueError(f"CSV row {row_number}: missing {column} time.")
    value = value.strip()
    error_message = (
        f"CSV row {row_number}: {column} must be a valid 24-hour time "
        "in H:MM or HH:MM format."
    )
    # Accepts "9:30" and "09:30"; rejects "9:3" because minutes need two digits.
    if re.fullmatch(r"[0-9]{1,2}:[0-9]{2}", value) is None:
        raise ValueError(error_message)
    try:
        parsed = datetime.strptime(value, "%H:%M").time()
    except ValueError:
        raise ValueError(error_message) from None
    return parsed


def read_timetable(csv_path: Path) -> list[ClassSession]:
    """Read weekly class entries from the shared timetable CSV."""
    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        headers = reader.fieldnames
        if not headers:
            raise ValueError("The timetable CSV is empty.")
        if len(headers) != len(set(headers)):
            raise ValueError("The timetable CSV contains duplicate column names.")
        missing = [column for column in REQUIRED_COLUMNS if column not in headers]
        if missing:
            raise ValueError(
                f"The timetable CSV is missing required columns: {', '.join(missing)}."
            )

        classes = []
        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f"CSV row {row_number}: too many columns.")
            if all(not value or not value.strip() for value in row.values()):
                continue

            day_value = (row.get("day") or "").strip().casefold()
            weekday = WEEKDAYS.get(day_value)
            if weekday is None:
                raise ValueError(
                    f"CSV row {row_number}: invalid day {row.get('day')!r}. "
                    "Use a 3-letter weekday abbreviation (Mon, Tue, Wed, Thu, "
                    "Fri, Sat, Sun) or the full weekday name."
                )

            start = _parse_time(row.get("start"), "start", row_number)
            end = _parse_time(row.get("end"), "end", row_number)
            if end <= start:
                raise ValueError(
                    f"CSV row {row_number}: end time must be after start time."
                )

            subject = (row.get("subject") or "").strip()
            room = (row.get("room") or "").strip()
            if not subject or not room:
                raise ValueError(
                    f"CSV row {row_number}: subject and room are required."
                )
            classes.append(
                ClassSession(weekday, start, end, subject, room)
            )

    if not classes:
        raise ValueError("The timetable CSV contains no class entries.")
    return classes


def first_date_on_or_after(weekday: int, from_date: date) -> date:
    """Return the first date on or after from_date for a Monday=0 weekday."""
    days_ahead = (weekday - from_date.weekday()) % 7
    return from_date + timedelta(days=days_ahead)


def _validate_date_range(from_date: date, until_date: date) -> None:
    if until_date < from_date:
        raise ValueError("--until must be on or after --from.")
    if until_date > MAX_UNTIL_DATE:
        raise ValueError(
            f"--until must be on or before {MAX_UNTIL_DATE.isoformat()}."
        )


def build_timetable_ics(
    classes: list[ClassSession], from_date: date, until_date: date
) -> bytes:
    """Build weekly recurring iCalendar events for the requested date range."""
    from icalendar import Calendar, Event, Timezone

    _validate_date_range(from_date, until_date)

    calendar = Calendar()
    calendar.add("prodid", "-//RVCE CLI//Timetable//EN")
    calendar.add("version", "2.0")
    calendar.add_component(
        Timezone.from_tzinfo(IST, first_date=from_date, last_date=until_date)
    )
    until_utc = datetime.combine(
        until_date,
        time.max.replace(microsecond=0),
        tzinfo=IST,
    ).astimezone(timezone.utc)
    for class_session in classes:
        first_date = first_date_on_or_after(class_session.weekday, from_date)
        if first_date > until_date:
            continue

        event = Event()
        event.add("uid", f"{uuid4()}@rvce-cli")
        event.add("dtstamp", datetime.now(timezone.utc))
        event.add("summary", class_session.subject)
        event.add("location", class_session.room)
        event.add(
            "dtstart",
            datetime.combine(first_date, class_session.start, tzinfo=IST),
        )
        event.add(
            "dtend",
            datetime.combine(first_date, class_session.end, tzinfo=IST),
        )
        event.add("rrule", {"freq": "weekly", "until": until_utc})
        calendar.add_component(event)

    return calendar.to_ical()

def _parse_date(value: str, option: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{option} must use YYYY-MM-DD format.") from None
    if parsed.isoformat() != value:
        raise ValueError(f"{option} must use YYYY-MM-DD format.")
    return parsed


@app.command()
def timetable(
    csv_path: Path = typer.Argument(..., help="CSV file containing weekly classes."),
    from_date: str = typer.Option(
        ..., "--from", help="First date to include, in YYYY-MM-DD format."
    ),
    until_date: str = typer.Option(
        ...,
        "--until",
        help=(
            "Last date to include in YYYY-MM-DD format; forever is not "
            f"supported (maximum {MAX_UNTIL_DATE.isoformat()})."
        ),
    ),
    output: Path = typer.Option(
        Path("timetable.ics"), "--output", help="Path for the generated ICS file."
    ),
    force: bool = typer.Option(
        False, "--force", help="Overwrite the output file if it already exists."
    ),
) -> None:
    """Create one weekly recurring calendar event for each timetable row."""
    try:
        first_day = _parse_date(from_date, "--from")
        last_day = _parse_date(until_date, "--until")
        _validate_date_range(first_day, last_day)
    except ValueError as error:
        fail(str(error))

    if csv_path.resolve() == output.resolve():
        fail("The output file must not be the same as the input CSV.")
    if output.exists() and not force:
        fail(f"{output} already exists. Use --force to overwrite it.")

    try:
        classes = read_timetable(csv_path)
        calendar_data = build_timetable_ics(classes, first_day, last_day)
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        fail(str(error))

    # Publish only after a complete write, so failures cannot leave a partial ICS
    # or truncate an existing file when --force is used.
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{output.name}.",
            suffix=".tmp",
            dir=output.parent,
            delete=False,
        ) as output_file:
            temporary_path = Path(output_file.name)
            output_file.write(calendar_data)

        if force:
            os.replace(temporary_path, output)
        else:
            os.link(temporary_path, output)
    except FileExistsError:
        fail(f"{output} already exists. Use --force to overwrite it.")
    except OSError as error:
        fail(f"Could not write {output}: {error}")
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    typer.echo(f"Wrote {output}")
