"""List upcoming coding contests from Codeforces, CodeChef, and LeetCode."""

import json
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.client import HTTPException, HTTPSConnection
from time import time
from typing import NamedTuple

import typer
from rich import print
from rich.console import Console
from rich.markup import escape
from rich.table import Table
from rich.text import Text

from rvce_cli.core.cache import get_cached, set_cached
from rvce_cli.core.formatting import fail

app = typer.Typer()
IST = timezone(timedelta(hours=5, minutes=30))
EPOCH_IST = datetime.fromtimestamp(0, IST)
REQUEST_TIMEOUT = 5
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_UPCOMING = 512
MAX_NAME_LENGTH = 256
CONTESTS_CACHE_KEY = "contests:codeforces"
CONTESTS_CACHE_TTL = 1800
USER_AGENT = "rvce-cli"

VALID_SITES = ("codeforces", "codechef", "leetcode")
SITE_OPTIONS = (*VALID_SITES, "all")
SITE_LABELS = {
    "codeforces": "Codeforces",
    "codechef": "CodeChef",
    "leetcode": "LeetCode",
}
LEETCODE_QUERY = "{ allContests { title titleSlug startTime duration } }"
CODECHEF_PATH = (
    "/api/list/contests/all?sort_by=START&sorting_order=asc&offset=0&mode=all"
)


class Contest(NamedTuple):
    name: str
    start: int
    duration: int
    site: str = "Codeforces"


class ContestFetchError(Exception):
    """Raised when a contest source returns an HTTP error or oversized payload."""


def _fetch_json(
    host: str,
    method: str,
    path: str,
    source: str,
    *,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> object:
    with closing(HTTPSConnection(host, timeout=REQUEST_TIMEOUT)) as connection:
        if body is None and headers is None:
            connection.request(method, path)
        else:
            connection.request(method, path, body=body, headers=headers or {})
        with closing(connection.getresponse()) as response:
            if response.status != 200:
                raise ContestFetchError(
                    f"{source} returned HTTP {response.status}. Try again later."
                )
            payload = response.read(MAX_RESPONSE_BYTES + 1)

    if len(payload) > MAX_RESPONSE_BYTES:
        raise ContestFetchError(f"The {source} response was too large.")
    return json.loads(payload.decode("utf-8"))


def _clean_name(raw_name: object) -> str:
    if not isinstance(raw_name, str) or len(raw_name) > MAX_NAME_LENGTH:
        raise ValueError
    cleaned = "".join(c if c.isprintable() else " " for c in raw_name).strip()
    if not cleaned:
        raise ValueError
    return cleaned


def _validate_duration(raw_duration: object) -> int:
    if type(raw_duration) is not int or not 0 < raw_duration < 2**31:
        raise ValueError
    return raw_duration


def _validate_start(raw_start: object) -> int:
    if type(raw_start) is not int:
        raise ValueError
    try:
        EPOCH_IST + timedelta(seconds=raw_start)
    except OverflowError as exc:
        raise ValueError from exc
    return raw_start


def _parse_iso_timestamp(value: object) -> int:
    if not isinstance(value, str):
        raise ValueError
    text = value.strip()
    if not text:
        raise ValueError
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError
    return int((parsed - EPOCH_IST).total_seconds())


def fetch_contests() -> list[object]:
    data = _fetch_json("codeforces.com", "GET", "/api/contest.list", "Codeforces")
    if not isinstance(data, dict) or data.get("status") != "OK":
        raise ValueError
    if not isinstance(data.get("result"), list):
        raise ValueError
    return data["result"]


def fetch_codechef_contests() -> list[object]:
    data = _fetch_json(
        "www.codechef.com",
        "GET",
        CODECHEF_PATH,
        "CodeChef",
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    if not isinstance(data, dict) or data.get("status") != "success":
        raise ValueError
    if not isinstance(data.get("future_contests"), list):
        raise ValueError
    return data["future_contests"]


def fetch_leetcode_contests() -> list[object]:
    payload = json.dumps({"query": LEETCODE_QUERY}).encode("utf-8")
    data = _fetch_json(
        "leetcode.com",
        "POST",
        "/graphql",
        "LeetCode",
        body=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    if not isinstance(data, dict) or data.get("errors"):
        raise ValueError
    inner = data.get("data")
    if not isinstance(inner, dict) or not isinstance(inner.get("allContests"), list):
        raise ValueError
    return inner["allContests"]


def upcoming_contests(records: list[object], now: int) -> list[Contest]:
    selected = []
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("phase"), str):
            raise ValueError
        if record["phase"] != "BEFORE" or "startTimeSeconds" not in record:
            continue
        start = _validate_start(record["startTimeSeconds"])
        if start <= now:
            continue
        name = _clean_name(record.get("name"))
        duration = _validate_duration(record.get("durationSeconds"))
        if len(selected) == MAX_UPCOMING:
            raise ValueError
        selected.append(Contest(name, start, duration, "Codeforces"))
    selected.sort(key=lambda contest: contest.start)
    return selected


def upcoming_codechef_contests(records: list[object], now: int) -> list[Contest]:
    selected = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError
        start = _validate_start(
            _parse_iso_timestamp(record.get("contest_start_date_iso"))
        )
        if start <= now:
            continue
        name = _clean_name(record.get("contest_name"))
        raw_duration = record.get("contest_duration")
        if isinstance(raw_duration, str):
            stripped = raw_duration.strip()
            if not stripped.isascii() or not stripped.isdigit():
                raise ValueError
            duration_minutes = int(stripped)
        elif type(raw_duration) is int:
            duration_minutes = raw_duration
        else:
            raise ValueError
        duration = _validate_duration(duration_minutes * 60)
        if len(selected) == MAX_UPCOMING:
            raise ValueError
        selected.append(Contest(name, start, duration, "CodeChef"))
    selected.sort(key=lambda contest: contest.start)
    return selected


def upcoming_leetcode_contests(records: list[object], now: int) -> list[Contest]:
    selected = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError
        start = _validate_start(record.get("startTime"))
        if start <= now:
            continue
        name = _clean_name(record.get("title"))
        duration = _validate_duration(record.get("duration"))
        if len(selected) == MAX_UPCOMING:
            raise ValueError
        selected.append(Contest(name, start, duration, "LeetCode"))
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


def _load_cached_contests(
    raw: object, now: int, site_label: str = "Codeforces"
) -> list[Contest] | None:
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
        try:
            EPOCH_IST + timedelta(seconds=start)
        except OverflowError:
            return None
        if start > now:
            selected.append(Contest(clean_name, start, duration, site_label))
    selected.sort(key=lambda contest: contest.start)
    return selected


def _fetch_site_contests(site: str, now: int, *, no_cache: bool) -> list[Contest]:
    label = SITE_LABELS[site]
    cache_key = f"contests:{site}"

    def clock() -> float:
        return float(now)

    contest_list: list[Contest] | None = None
    if not no_cache:
        cached = get_cached(cache_key, CONTESTS_CACHE_TTL, now=clock)
        if cached is not None:
            contest_list = _load_cached_contests(cached, now, label)

    if contest_list is None:
        if site == "codeforces":
            records = fetch_contests()
            contest_list = upcoming_contests(records, now)
        elif site == "codechef":
            records = fetch_codechef_contests()
            contest_list = upcoming_codechef_contests(records, now)
        else:
            records = fetch_leetcode_contests()
            contest_list = upcoming_leetcode_contests(records, now)

        set_cached(
            cache_key,
            [
                {"name": c.name, "start": c.start, "duration": c.duration}
                for c in contest_list
            ],
            now=clock,
        )

    return contest_list


@app.command()
def contests(
    upcoming: bool = typer.Option(False, "--upcoming", help="Show upcoming contests."),
    site: str = typer.Option(
        "codeforces",
        "--site",
        help="Contest source: codeforces, codechef, leetcode, or all.",
    ),
    no_cache: bool = typer.Option(
        False, "--no-cache", help="Bypass the cache and fetch fresh contests."
    ),
) -> None:
    """List upcoming contests from Codeforces, CodeChef, or LeetCode in IST."""
    normalized_site = site.strip().lower()
    if normalized_site not in SITE_OPTIONS:
        valid = ", ".join(SITE_OPTIONS)
        fail(f"Invalid site '{site}'. Choose from: {valid}.")

    if not upcoming:
        print("Use rvce contests --upcoming to list upcoming contests.")
        return

    selected_sites = VALID_SITES if normalized_site == "all" else (normalized_site,)
    title = (
        "Upcoming Contests"
        if normalized_site == "all"
        else f"Upcoming {SITE_LABELS[normalized_site]} Contests"
    )
    table = Table(title=title)
    for header in ("Site", "Contest", "Start (IST)", "Duration", "Starts In"):
        table.add_column(header, overflow="fold")

    now = int(time())
    all_contests: list[Contest] = []
    errors: list[str] = []
    succeeded = 0

    for site_key in selected_sites:
        label = SITE_LABELS[site_key]
        try:
            all_contests.extend(_fetch_site_contests(site_key, now, no_cache=no_cache))
            succeeded += 1
        except ContestFetchError as exc:
            errors.append(str(exc))
        except TimeoutError:
            errors.append(f"{label} request timed out. Try again later.")
        except (OSError, HTTPException):
            errors.append(
                f"Could not reach {label}. Check your connection and try again."
            )
        except (ValueError, OverflowError, RecursionError):
            errors.append(f"Received an invalid response from {label}.")

    if succeeded == 0:
        if len(selected_sites) == 1:
            fail(errors[0])
        fail(f"Failed to fetch contests from all sources. {' '.join(errors)}")

    if errors:
        stderr = Console(stderr=True)
        for err in errors:
            stderr.print(f"[yellow]Warning:[/yellow] {escape(err)}")

    all_contests.sort(key=lambda contest: (contest.start, contest.site, contest.name))
    for contest in all_contests:
        start = EPOCH_IST + timedelta(seconds=contest.start)
        table.add_row(
            Text(contest.site),
            Text(contest.name),
            start.strftime("%d %b %Y, %H:%M"),
            format_duration(contest.duration),
            format_duration(contest.start - now, countdown=True),
        )

    empty_message = (
        "No upcoming contests found."
        if normalized_site == "all"
        else f"No upcoming {SITE_LABELS[normalized_site]} contests found."
    )
    print(table if table.row_count else empty_message)
