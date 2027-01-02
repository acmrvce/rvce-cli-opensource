"""Loader and validation helpers for bundled rvce.edu.in JSON datasets."""

from __future__ import annotations

import importlib.resources
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from rich.console import Console
from rich.markup import escape

from rvce_cli.core.formatting import fail

OFFICIAL_HOST = "rvce.edu.in"
DEFAULT_STALE_DAYS = 180

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\Z")


@dataclass(frozen=True)
class Dataset:
    """Validated dataset loaded from a bundled JSON file or explicit path."""

    name: str
    entries: list[dict[str, Any]]
    oldest_checked_at: date | None
    latest_checked_at: date | None
    source_urls: tuple[str, ...]

    def is_stale(
        self,
        *,
        today: date | None = None,
        max_age_days: int = DEFAULT_STALE_DAYS,
    ) -> bool:
        """Return True if the oldest entry exceeds max_age_days."""
        if self.oldest_checked_at is None:
            return False
        return is_stale(
            self.oldest_checked_at,
            today=today,
            max_age_days=max_age_days,
        )


def validate_official_url(value: object) -> str:
    """Validate that value is an HTTPS URL on rvce.edu.in (or a subdomain)."""
    if not isinstance(value, str):
        raise ValueError(f"source_url must be a string, got {type(value).__name__}.")

    url = value.strip()
    if not url or any(ch.isspace() for ch in url):
        raise ValueError("URL must be a non-empty string without whitespace.")

    parsed = urlsplit(url)
    if parsed.scheme != "https":
        raise ValueError(f"URL must use https://, got '{url}'.")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"URL must not contain embedded credentials: '{url}'.")

    host = parsed.hostname
    if not host or host.endswith(".") or "" in host.split("."):
        raise ValueError(f"URL has an invalid hostname: '{url}'.")

    if host == "rvce.ac.in" or host.endswith(".rvce.ac.in"):
        raise ValueError(
            f"URL host '{host}' is not allowed: rvce.ac.in belongs to a different "
            f"college. Only {OFFICIAL_HOST} URLs are allowed."
        )

    if host != OFFICIAL_HOST and not host.endswith(f".{OFFICIAL_HOST}"):
        raise ValueError(
            f"URL host '{host}' is not allowed. Only {OFFICIAL_HOST} URLs are allowed."
        )

    return url


def parse_checked_at(value: object) -> date:
    """Parse a strict YYYY-MM-DD date string."""
    if not isinstance(value, str):
        raise ValueError(f"checked_at must be a string, got {type(value).__name__}.")

    if not _DATE_RE.match(value):
        raise ValueError(f"checked_at must use YYYY-MM-DD format, got '{value}'.")

    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            f"checked_at is not a valid calendar date: '{value}'."
        ) from exc


def validate_dataset(raw: object, *, name: str) -> Dataset:
    """Validate a decoded JSON dataset payload and return a Dataset."""
    if not isinstance(raw, dict):
        raise ValueError(
            f"Dataset '{name}' must be a JSON object, got {type(raw).__name__}."
        )

    if "official_url" in raw:
        try:
            validate_official_url(raw["official_url"])
        except ValueError as exc:
            raise ValueError(
                f"Invalid official_url in dataset '{name}': {exc}"
            ) from exc

    if "entries" not in raw or not isinstance(raw["entries"], list):
        raise ValueError(f"Dataset '{name}' must contain an 'entries' list.")

    validated_entries: list[dict[str, Any]] = []
    oldest: date | None = None
    latest: date | None = None
    seen_urls: set[str] = set()
    ordered_urls: list[str] = []

    for idx, entry in enumerate(raw["entries"]):
        if not isinstance(entry, dict):
            raise ValueError(f"Entry {idx} in dataset '{name}' must be a JSON object.")

        if "source_url" not in entry:
            raise ValueError(
                f"Entry {idx} in dataset '{name}' is missing 'source_url'."
            )
        try:
            source_url = validate_official_url(entry["source_url"])
        except ValueError as exc:
            raise ValueError(
                f"Entry {idx} in dataset '{name}' has invalid 'source_url': {exc}"
            ) from exc

        if "checked_at" not in entry:
            raise ValueError(
                f"Entry {idx} in dataset '{name}' is missing 'checked_at'."
            )
        try:
            checked_date = parse_checked_at(entry["checked_at"])
        except ValueError as exc:
            raise ValueError(
                f"Entry {idx} in dataset '{name}' has invalid 'checked_at': {exc}"
            ) from exc

        normalized = dict(entry)
        normalized["source_url"] = source_url
        normalized["checked_at"] = checked_date.isoformat()
        validated_entries.append(normalized)

        if oldest is None or checked_date < oldest:
            oldest = checked_date
        if latest is None or checked_date > latest:
            latest = checked_date
        if source_url not in seen_urls:
            seen_urls.add(source_url)
            ordered_urls.append(source_url)

    return Dataset(
        name=name,
        entries=validated_entries,
        oldest_checked_at=oldest,
        latest_checked_at=latest,
        source_urls=tuple(ordered_urls),
    )


def _validate_date(value: object, label: str) -> date:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise ValueError(
            f"{label} must be a date (not datetime), got {type(value).__name__}."
        )
    return value


def is_stale(
    checked_at: date,
    *,
    today: date | None = None,
    max_age_days: int = DEFAULT_STALE_DAYS,
) -> bool:
    """Return True if checked_at is strictly older than max_age_days."""
    if type(max_age_days) is not int or max_age_days < 0:
        raise ValueError(
            f"max_age_days must be a non-negative integer, got {max_age_days!r}."
        )

    checked = _validate_date(checked_at, "checked_at")
    reference = date.today() if today is None else _validate_date(today, "today")
    return (reference - checked).days > max_age_days


def format_staleness_warning(
    checked_at: date,
    *,
    source_url: str | None = None,
    today: date | None = None,
    max_age_days: int = DEFAULT_STALE_DAYS,
) -> str | None:
    """Return a staleness warning message if checked_at is stale, else None."""
    if not is_stale(checked_at, today=today, max_age_days=max_age_days):
        return None

    reference = date.today() if today is None else _validate_date(today, "today")
    age_days = (reference - checked_at).days
    where = source_url if source_url else f"https://{OFFICIAL_HOST}"
    return (
        f"This data was last checked on {checked_at.isoformat()} "
        f"({age_days} days ago). Confirm current details at {where}."
    )


def warn_if_stale(
    checked_at: date | None,
    *,
    source_url: str | None = None,
    today: date | None = None,
    max_age_days: int = DEFAULT_STALE_DAYS,
) -> bool:
    """Print a staleness warning to stderr if checked_at is stale."""
    if checked_at is None:
        return False

    message = format_staleness_warning(
        checked_at,
        source_url=source_url,
        today=today,
        max_age_days=max_age_days,
    )
    if message is None:
        return False

    Console(stderr=True).print(f"[yellow]Warning:[/yellow] {escape(message)}")
    return True


def _normalize_dataset_filename(name: str) -> str:
    if not isinstance(name, str):
        raise ValueError("Dataset name must be a non-empty string.")

    stripped = name.strip()
    if (
        not stripped
        or "/" in stripped
        or "\\" in stripped
        or ".." in stripped
        or Path(stripped).name != stripped
    ):
        raise ValueError(f"Invalid dataset name '{name}'.")

    return stripped if stripped.endswith(".json") else f"{stripped}.json"


def load_dataset(name: str, *, path: Path | None = None) -> Dataset:
    """Load and validate a packaged dataset or an explicit JSON file path."""
    if path is not None:
        try:
            text = path.read_text(encoding="utf-8")
            parsed = json.loads(text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            fail(f"Could not read dataset '{path}': {exc}")

        try:
            return validate_dataset(parsed, name=name)
        except ValueError as exc:
            fail(f"Invalid dataset '{path}': {exc}")

    try:
        filename = _normalize_dataset_filename(name)
    except ValueError as exc:
        fail(f"Invalid dataset name '{name}': {exc}")

    try:
        resource = importlib.resources.files("rvce_cli.data").joinpath(filename)
        text = resource.read_text(encoding="utf-8")
        parsed = json.loads(text)
    except (
        FileNotFoundError,
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        fail(f"Could not read dataset '{name}': {exc}")

    try:
        return validate_dataset(parsed, name=name)
    except ValueError as exc:
        fail(f"Invalid dataset '{name}': {exc}")
