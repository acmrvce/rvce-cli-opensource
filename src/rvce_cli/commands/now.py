"""Show the current and next class from a weekly timetable CSV."""

import csv
from datetime import datetime
from math import ceil
from pathlib import Path

import typer

from rvce_cli.commands.timetable import IST, ClassSession, read_timetable
from rvce_cli.core.formatting import fail

app = typer.Typer()


def class_status(
    classes: list[ClassSession], current_time: datetime
) -> tuple[str, str]:
    """Return current and next class messages for today, in campus local time."""
    if current_time.tzinfo is not None:
        current_time = current_time.astimezone(IST)
    today = sorted(
        (session for session in classes if session.weekday == current_time.weekday()),
        key=lambda session: session.start,
    )
    clock_time = current_time.time()
    current = next(
        (session for session in today if session.start <= clock_time < session.end),
        None,
    )
    upcoming = next((session for session in today if session.start > clock_time), None)

    if current is not None:
        end = datetime.combine(current_time.date(), current.end)
        remaining = ceil((end - current_time.replace(tzinfo=None)).total_seconds() / 60)
        now_message = (
            f"{current.subject}, room {current.room} (ends in {remaining} min)"
        )
    elif not today:
        now_message = "No classes today"
    elif clock_time < today[0].start:
        now_message = "No class yet"
    elif upcoming is not None:
        now_message = "Break"
    else:
        now_message = "Classes finished for today"

    next_message = (
        f"{upcoming.subject}, room {upcoming.room} at {upcoming.start:%H:%M}"
        if upcoming is not None
        else "No more classes today"
    )
    return now_message, next_message


def campus_now() -> datetime:
    """Read the current campus-local time at the command boundary."""
    return datetime.now(IST)


@app.command()
def now(
    file: Path = typer.Option(
        ..., "--file", help="CSV file containing weekly classes."
    ),
) -> None:
    """Show your current class and the next class today (IST)."""
    try:
        classes = read_timetable(file)
    except (OSError, UnicodeError, csv.Error, ValueError) as error:
        fail(str(error))

    current, upcoming = class_status(classes, campus_now())
    typer.echo(f"Now:   {current}")
    typer.echo(f"Next:  {upcoming}")
