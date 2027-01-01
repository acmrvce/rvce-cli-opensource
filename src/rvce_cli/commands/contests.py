"""List upcoming Codeforces contests."""

import json
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.client import HTTPException, HTTPSConnection
from time import time
from typing import NamedTuple

import typer
from rich import print
from rich.table import Table
from rich.text import Text

from rvce_cli.core.cache import get_cached, set_cached
from rvce_cli.core.formatting import fail

app = typer.Typer()
IST = timezone(timedelta(hours=5, minutes=30))
EPOCH_IST = datetime.fromtimestamp(0, IST)
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_UPCOMING = 512
MAX_NAME_LENGTH = 256
CONTESTS_CACHE_KEY = "contests:codeforces"
CONTESTS_CACHE_TTL = 1800


class Contest(NamedTuple):
    name: str
    start: int
    duration: int


def fetch_contests() -> list[object]:
    with closing(HTTPSConnection("codeforces.com", timeout=5)) as connection:
        connection.request("GET", "/api/contest.list")
        with closing(connection.getresponse()) as response:
            if response.status != 200:
                fail(f"Codeforces returned HTTP {response.status}. Try again later.")
            body = response.read(MAX_RESPONSE_BYTES + 1)

    if len(body) > MAX_RESPONSE_BYTES:
        fail("The Codeforces response was too large.")
    data = json.loads(body.decode("utf-8"))
    if not isinstance(data, dict) or data.get("status") != "OK":
        raise ValueError
    if not isinstance(data.get("result"), list):
        raise ValueError
    return data["result"]


def upcoming_contests(records: list[object], now: int) -> list[Contest]:
    selected = []
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("phase"), str):
            raise ValueError
        if record["phase"] != "BEFORE" or "startTimeSeconds" not in record:
            continue
        start = record["startTimeSeconds"]
        if type(start) is not int:
            raise ValueError
        if start <= now:
            continue
        name = record.get("name")
        duration = record.get("durationSeconds")
        if not isinstance(name, str) or len(name) > MAX_NAME_LENGTH:
            raise ValueError
        name = "".join(c if c.isprintable() else " " for c in name).strip()
        if not name or type(duration) is not int or not 0 < duration < 2**31:
            raise ValueError
        if len(selected) == MAX_UPCOMING:
            raise ValueError
        selected.append(Contest(name, start, duration))
    selected.sort(key=lambda contest: contest.start)
    return selected


def format_duration(seconds: int, *, countdown: bool = False) -> str:
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    days = 0
    if countdown:
        days, hours = divmod(hours, 24)
        if days or hours or minutes:
            seconds = 0
    parts = ((days, "d"), (hours, "h"), (minutes, "m"), (seconds, "s"))
    return " ".join(f"{value}{unit}" for value, unit in parts if value) or "0s"


def _load_cached_contests(raw: object, now: int) -> list[Contest] | None:
    if not isinstance(raw, list) or len(raw) > MAX_UPCOMING:
        return None
    selected: list[Contest] = []
    for item in raw:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        start = item.get("start")
        duration = item.get("duration")
        if (
            not isinstance(name, str)
            or len(name) > MAX_NAME_LENGTH
            or type(start) is not int
            or type(duration) is not int
            or not 0 < duration < 2**31
        ):
            return None
        clean_name = "".join(c if c.isprintable() else " " for c in name).strip()
        if not clean_name:
            return None
        if start > now:
            selected.append(Contest(clean_name, start, duration))
    selected.sort(key=lambda contest: contest.start)
    return selected


@app.command()
def contests(
    upcoming: bool = typer.Option(False, "--upcoming", help="Show upcoming contests."),
    no_cache: bool = typer.Option(
        False, "--no-cache", help="Bypass the cache and fetch fresh contests."
    ),
) -> None:
    """List Codeforces contests with start times in IST."""
    if not upcoming:
        print("Use rvce contests --upcoming to list upcoming Codeforces contests.")
        return

    table = Table(title="Upcoming Codeforces Contests")
    for header in ("Contest", "Start (IST)", "Duration", "Starts In"):
        table.add_column(header, overflow="fold")

    try:
        now = int(time())

        def clock() -> float:
            return float(now)

        contest_list: list[Contest] | None = None
        if not no_cache:
            cached = get_cached(CONTESTS_CACHE_KEY, CONTESTS_CACHE_TTL, now=clock)
            if cached is not None:
                contest_list = _load_cached_contests(cached, now)

        if contest_list is None:
            records = fetch_contests()
            contest_list = upcoming_contests(records, now)
            set_cached(
                CONTESTS_CACHE_KEY,
                [
                    {"name": c.name, "start": c.start, "duration": c.duration}
                    for c in contest_list
                ],
                now=clock,
            )

        for contest in contest_list:
            start = EPOCH_IST + timedelta(seconds=contest.start)
            table.add_row(
                Text(contest.name),
                start.strftime("%d %b %Y, %H:%M"),
                format_duration(contest.duration),
                format_duration(contest.start - now, countdown=True),
            )
    except TimeoutError:
        fail("Codeforces request timed out. Try again later.")
    except (OSError, HTTPException):
        fail("Could not reach Codeforces. Check your connection and try again.")
    except (ValueError, OverflowError, RecursionError):
        fail("Received an invalid response from Codeforces.")

    print(table if table.row_count else "No upcoming Codeforces contests found.")
