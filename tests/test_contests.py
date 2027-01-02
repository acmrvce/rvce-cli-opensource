"""Tests for multi-site contest fetching, parsing, caching, and CLI output."""

import json
from datetime import datetime, timezone
from http.client import HTTPException
from unittest.mock import patch

import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.commands import contests as contests_module
from rvce_cli.commands.contests import (
    MAX_RESPONSE_BYTES,
    ContestFetchError,
    _load_cached_contests,
    fetch_codechef_contests,
    fetch_contests,
    fetch_leetcode_contests,
    upcoming_codechef_contests,
    upcoming_contests,
    upcoming_leetcode_contests,
)
from rvce_cli.core.cache import get_cached, set_cached
from rvce_cli.main import app

NOW = 1798878600  # 2027-01-02T08:30:00Z


@pytest.fixture(autouse=True)
def isolated_cache_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("RVCE_CLI_CACHE_DIR", str(tmp_path / "cache"))


def _cf_record(name="CF Round 1", offset=3600, duration=7200, phase="BEFORE"):
    return {
        "phase": phase,
        "name": name,
        "startTimeSeconds": NOW + offset,
        "durationSeconds": duration,
    }


def _cc_record(name="Starters 272", iso="2027-01-06T20:00:00+05:30", duration="120"):
    return {
        "contest_id": "85450",
        "contest_code": "START272",
        "contest_name": name,
        "contest_start_date_iso": iso,
        "contest_duration": duration,
    }


def _lc_record(name="Weekly Contest 535", offset=7200, duration=5400):
    return {
        "title": name,
        "titleSlug": name.lower().replace(" ", "-"),
        "startTime": NOW + offset,
        "duration": duration,
    }


def _mock_http(connection, payload, *, status=200):
    response = connection.return_value.getresponse.return_value
    response.status = status
    if isinstance(payload, bytes):
        response.read.return_value = payload
    else:
        response.read.return_value = json.dumps(payload).encode("utf-8")


# --- Help & option validation ---


def test_help_documents_site_option():
    result = CliRunner().invoke(app, ["contests", "--help"])
    assert result.exit_code == 0
    plain = Text.from_ansi(result.output).plain
    assert "--site" in plain
    for value in ("codeforces", "codechef", "leetcode", "all"):
        assert value in plain
    assert "codeforces" in plain


@pytest.mark.parametrize("bad_site", ["atcoder", "", "   ", "cf"])
def test_invalid_site_exits_with_error(bad_site):
    result = CliRunner().invoke(app, ["contests", "--upcoming", "--site", bad_site])
    assert result.exit_code == 1
    plain = Text.from_ansi(result.output).plain
    assert "Invalid site" in plain
    for valid in ("codeforces", "codechef", "leetcode", "all"):
        assert valid in plain


def test_no_upcoming_flag_prints_hint():
    result = CliRunner().invoke(app, ["contests"])
    assert result.exit_code == 0
    assert "--upcoming" in Text.from_ansi(result.output).plain


# --- Default & single-site CLI behavior ---


def test_default_site_calls_only_codeforces():
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(
            "rvce_cli.commands.contests.fetch_contests",
            return_value=[_cf_record("CF Alpha", offset=3600)],
        ) as cf_mock,
        patch("rvce_cli.commands.contests.fetch_codechef_contests") as cc_mock,
        patch("rvce_cli.commands.contests.fetch_leetcode_contests") as lc_mock,
    ):
        result = CliRunner().invoke(
            app, ["contests", "--upcoming"], env={"COLUMNS": "120"}
        )

    assert result.exit_code == 0
    cf_mock.assert_called_once()
    cc_mock.assert_not_called()
    lc_mock.assert_not_called()
    plain = Text.from_ansi(result.output).plain
    assert "Upcoming Codeforces Contests" in plain
    assert "Site" in plain
    assert "Codeforces" in plain
    assert "CF Alpha" in plain


@pytest.mark.parametrize(
    ("site_arg", "target_patch", "records", "expected_site", "expected_name"),
    [
        (
            "codeforces",
            "rvce_cli.commands.contests.fetch_contests",
            [_cf_record("CF Round 999", offset=3600)],
            "Codeforces",
            "CF Round 999",
        ),
        (
            "codechef",
            "rvce_cli.commands.contests.fetch_codechef_contests",
            [
                _cc_record(
                    "Monday Munch 036",
                    iso="2027-01-04T19:00:00+05:30",
                    duration="180",
                )
            ],
            "CodeChef",
            "Monday Munch 036",
        ),
        (
            "leetcode",
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            [_lc_record("Biweekly Contest 199", offset=5400)],
            "LeetCode",
            "Biweekly Contest 199",
        ),
        (
            "LeetCode",
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            [_lc_record("Weekly Contest 535", offset=7200)],
            "LeetCode",
            "Weekly Contest 535",
        ),
        (
            "  CodeChef  ",
            "rvce_cli.commands.contests.fetch_codechef_contests",
            [
                _cc_record(
                    "Starters 272",
                    iso="2027-01-06T20:00:00+05:30",
                    duration="120",
                )
            ],
            "CodeChef",
            "Starters 272",
        ),
    ],
)
def test_single_site_invocation(
    site_arg, target_patch, records, expected_site, expected_name
):
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(target_patch, return_value=records) as mock_fetch,
    ):
        result = CliRunner().invoke(
            app,
            ["contests", "--upcoming", "--site", site_arg],
            env={"COLUMNS": "120"},
        )

    assert result.exit_code == 0
    mock_fetch.assert_called_once()
    plain = Text.from_ansi(result.output).plain
    assert expected_site in plain
    assert expected_name in plain


# --- Multi-site (--site all) ---


def test_site_all_combines_and_sorts_by_start_time():
    cc_early_iso = datetime.fromtimestamp(NOW + 1800, timezone.utc).isoformat()
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(
            "rvce_cli.commands.contests.fetch_contests",
            return_value=[_cf_record("CF Latest", offset=9000)],
        ),
        patch(
            "rvce_cli.commands.contests.fetch_codechef_contests",
            return_value=[_cc_record("CC Earliest", iso=cc_early_iso, duration="120")],
        ),
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            return_value=[_lc_record("[red]LC Middle[/red]", offset=5400)],
        ),
    ):
        result = CliRunner().invoke(
            app,
            ["contests", "--upcoming", "--site", "all"],
            env={"COLUMNS": "120"},
        )

    assert result.exit_code == 0
    plain = Text.from_ansi(result.output).plain
    assert "Upcoming Contests" in plain
    assert "Site" in plain
    assert all(s in plain for s in ("CodeChef", "LeetCode", "Codeforces"))
    assert (
        plain.index("CC Earliest")
        < plain.index("[red]LC Middle[/red]")
        < plain.index("CF Latest")
    )


def test_site_all_no_contests_message():
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch("rvce_cli.commands.contests.fetch_contests", return_value=[]),
        patch("rvce_cli.commands.contests.fetch_codechef_contests", return_value=[]),
        patch("rvce_cli.commands.contests.fetch_leetcode_contests", return_value=[]),
    ):
        result = CliRunner().invoke(app, ["contests", "--upcoming", "--site", "all"])

    assert result.exit_code == 0
    assert "No upcoming contests found." in Text.from_ansi(result.output).plain


def test_site_all_partial_failure_one_fails():
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(
            "rvce_cli.commands.contests.fetch_contests",
            return_value=[_cf_record("CF Up", offset=3600)],
        ),
        patch(
            "rvce_cli.commands.contests.fetch_codechef_contests",
            return_value=[
                _cc_record(
                    "CC Up",
                    iso="2027-01-04T19:00:00+05:30",
                    duration="180",
                )
            ],
        ),
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            side_effect=TimeoutError,
        ),
    ):
        result = CliRunner().invoke(
            app,
            ["contests", "--upcoming", "--site", "all"],
            env={"COLUMNS": "120"},
        )

    assert result.exit_code == 0
    plain = Text.from_ansi(result.output).plain
    assert "Warning:" in plain
    assert "LeetCode request timed out" in plain
    assert "CF Up" in plain
    assert "CC Up" in plain


def test_site_all_partial_failure_two_fail():
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(
            "rvce_cli.commands.contests.fetch_contests",
            side_effect=ContestFetchError("Codeforces [bold]503[/bold]"),
        ),
        patch(
            "rvce_cli.commands.contests.fetch_codechef_contests",
            return_value=[
                _cc_record(
                    "CC Survivor",
                    iso="2027-01-04T19:00:00+05:30",
                    duration="120",
                )
            ],
        ),
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            side_effect=ValueError("bad json"),
        ),
    ):
        result = CliRunner().invoke(
            app,
            ["contests", "--upcoming", "--site", "all"],
            env={"COLUMNS": "120"},
        )

    assert result.exit_code == 0
    plain = Text.from_ansi(result.output).plain
    assert "Codeforces [bold]503[/bold]" in plain
    assert "Received an invalid response from LeetCode." in plain
    assert "CC Survivor" in plain


def test_single_site_failure_exits_1():
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            side_effect=HTTPException("boom"),
        ),
    ):
        result = CliRunner().invoke(
            app, ["contests", "--upcoming", "--site", "leetcode"]
        )

    assert result.exit_code == 1
    assert "Could not reach LeetCode" in Text.from_ansi(result.output).plain


def test_site_all_when_every_source_fails_exits_1():
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(
            "rvce_cli.commands.contests.fetch_contests",
            side_effect=TimeoutError,
        ),
        patch(
            "rvce_cli.commands.contests.fetch_codechef_contests",
            side_effect=ContestFetchError("CodeChef returned HTTP 502."),
        ),
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            side_effect=ValueError,
        ),
    ):
        result = CliRunner().invoke(app, ["contests", "--upcoming", "--site", "all"])

    assert result.exit_code == 1
    plain = Text.from_ansi(result.output).plain
    assert "Failed to fetch contests from all sources." in plain
    assert "Codeforces" in plain
    assert "CodeChef" in plain
    assert "LeetCode" in plain


# --- Per-site caching ---


def test_per_site_cache_keys_and_isolation():
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(
            "rvce_cli.commands.contests.fetch_contests",
            return_value=[_cf_record("CF Cached", offset=3600)],
        ) as cf_mock,
        patch(
            "rvce_cli.commands.contests.fetch_codechef_contests",
            return_value=[
                _cc_record(
                    "CC Cached",
                    iso="2027-01-04T19:00:00+05:30",
                    duration="120",
                )
            ],
        ) as cc_mock,
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            side_effect=TimeoutError,
        ) as lc_mock,
    ):
        first = CliRunner().invoke(
            app, ["contests", "--upcoming", "--site", "all"], env={"COLUMNS": "120"}
        )

    assert first.exit_code == 0
    assert cf_mock.call_count == 1
    assert cc_mock.call_count == 1
    assert lc_mock.call_count == 1

    clock = lambda: float(NOW)  # noqa: E731
    assert get_cached("contests:codeforces", 1800, now=clock) is not None
    assert get_cached("contests:codechef", 1800, now=clock) is not None
    assert get_cached("contests:leetcode", 1800, now=clock) is None

    # Second run: CF and CC come from cache; only LC refetches and now succeeds.
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW + 60),
        patch("rvce_cli.commands.contests.fetch_contests") as cf_mock2,
        patch("rvce_cli.commands.contests.fetch_codechef_contests") as cc_mock2,
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            return_value=[_lc_record("LC Recovered", offset=7200)],
        ) as lc_mock2,
    ):
        second = CliRunner().invoke(
            app, ["contests", "--upcoming", "--site", "all"], env={"COLUMNS": "120"}
        )

    assert second.exit_code == 0
    cf_mock2.assert_not_called()
    cc_mock2.assert_not_called()
    lc_mock2.assert_called_once()
    plain = Text.from_ansi(second.output).plain
    assert all(name in plain for name in ("CF Cached", "CC Cached", "LC Recovered"))
    assert (
        get_cached("contests:leetcode", 1800, now=lambda: float(NOW + 60)) is not None
    )


def test_no_cache_bypasses_all_requested_sites():
    clock = lambda: float(NOW)  # noqa: E731
    set_cached(
        "contests:codeforces",
        [{"name": "CF Old", "start": NOW + 3600, "duration": 7200}],
        now=clock,
    )
    set_cached(
        "contests:codechef",
        [{"name": "CC Old", "start": NOW + 4000, "duration": 7200}],
        now=clock,
    )
    set_cached(
        "contests:leetcode",
        [{"name": "LC Old", "start": NOW + 4400, "duration": 5400}],
        now=clock,
    )

    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW + 30),
        patch(
            "rvce_cli.commands.contests.fetch_contests",
            return_value=[_cf_record("CF Fresh", offset=3600)],
        ) as cf_mock,
        patch(
            "rvce_cli.commands.contests.fetch_codechef_contests",
            return_value=[
                _cc_record(
                    "CC Fresh",
                    iso="2027-01-04T19:00:00+05:30",
                    duration="120",
                )
            ],
        ) as cc_mock,
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            return_value=[_lc_record("LC Fresh", offset=5400)],
        ) as lc_mock,
    ):
        result = CliRunner().invoke(
            app,
            ["contests", "--upcoming", "--site", "all", "--no-cache"],
            env={"COLUMNS": "120"},
        )

    assert result.exit_code == 0
    cf_mock.assert_called_once()
    cc_mock.assert_called_once()
    lc_mock.assert_called_once()
    plain = Text.from_ansi(result.output).plain
    for fresh in ("CF Fresh", "CC Fresh", "LC Fresh"):
        assert fresh in plain
    for old in ("CF Old", "CC Old", "LC Old"):
        assert old not in plain


# --- Rich markup safety ---


def test_markup_injection_is_rendered_literally():
    with (
        patch("rvce_cli.commands.contests.time", return_value=NOW),
        patch(
            "rvce_cli.commands.contests.fetch_leetcode_contests",
            return_value=[_lc_record("[red]Evil Contest[/red]", offset=3600)],
        ),
    ):
        result = CliRunner().invoke(
            app,
            ["contests", "--upcoming", "--site", "leetcode"],
            env={"COLUMNS": "120"},
        )

    assert result.exit_code == 0
    assert "[red]Evil Contest[/red]" in Text.from_ansi(result.output).plain


# --- Parser unit tests ---


def test_upcoming_codeforces_parser():
    records = [
        _cf_record("Later", offset=7200, duration=3600),
        _cf_record("Past", offset=-60),
        _cf_record("Now", offset=0),
        {"phase": "FINISHED", "name": "Done"},
        {"phase": "BEFORE", "name": "NoStart"},
        _cf_record("Sooner\nName", offset=1800, duration=5400),
    ]
    parsed = upcoming_contests(records, NOW)
    assert [(c.site, c.name, c.duration) for c in parsed] == [
        ("Codeforces", "Sooner Name", 5400),
        ("Codeforces", "Later", 3600),
    ]


def test_upcoming_codechef_parser_offsets_and_z():
    z_iso = (
        datetime.fromtimestamp(NOW + 3600, timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )
    offset_iso = "2027-01-04T19:00:00+05:30"
    past_iso = datetime.fromtimestamp(NOW - 60, timezone.utc).isoformat()
    records = [
        _cc_record("Offset Contest", iso=offset_iso, duration="180"),
        _cc_record("Z Contest", iso=z_iso, duration=90),
        _cc_record("Past Contest", iso=past_iso, duration="120"),
    ]
    parsed = upcoming_codechef_contests(records, NOW)
    assert len(parsed) == 2
    assert parsed[0].site == "CodeChef"
    assert parsed[0].name == "Z Contest"
    assert parsed[0].start == NOW + 3600
    assert parsed[0].duration == 90 * 60
    assert parsed[1].name == "Offset Contest"
    assert parsed[1].duration == 180 * 60


@pytest.mark.parametrize(
    "bad_record",
    [
        "not-a-dict",
        _cc_record(iso="2027-01-04T19:00:00"),  # naive timestamp
        _cc_record(iso="not-a-date"),
        _cc_record(iso=12345),
        _cc_record(duration="0"),
        _cc_record(duration="-10"),
        _cc_record(duration="abc"),
        _cc_record(duration=True),
        _cc_record(name="   "),
    ],
)
def test_upcoming_codechef_parser_rejects_invalid_records(bad_record):
    with pytest.raises(ValueError):
        upcoming_codechef_contests([bad_record], NOW)


def test_upcoming_leetcode_parser():
    records = [
        _lc_record("Later LC", offset=10800, duration=5400),
        _lc_record("Past LC", offset=-3600, duration=5400),
        _lc_record("Exact Now", offset=0, duration=5400),
        _lc_record("Earlier LC", offset=3600, duration=5400),
    ]
    parsed = upcoming_leetcode_contests(records, NOW)
    assert [(c.site, c.name, c.start, c.duration) for c in parsed] == [
        ("LeetCode", "Earlier LC", NOW + 3600, 5400),
        ("LeetCode", "Later LC", NOW + 10800, 5400),
    ]


@pytest.mark.parametrize(
    "bad_record",
    [
        "not-a-dict",
        {"title": "Missing start", "duration": 5400},
        {"title": "Bool start", "startTime": True, "duration": 5400},
        _lc_record(name="", offset=3600),
        _lc_record(duration=0, offset=3600),
        _lc_record(duration="5400", offset=3600),
        {"title": "Overflow start", "startTime": 10**18, "duration": 5400},
    ],
)
def test_upcoming_leetcode_parser_rejects_invalid_records(bad_record):
    with pytest.raises(ValueError):
        upcoming_leetcode_contests([bad_record], NOW)


def test_load_cached_contests_rejects_overflowing_start():
    raw = [{"name": "Overflow", "start": 10**18, "duration": 5400}]
    assert _load_cached_contests(raw, NOW, "LeetCode") is None


def test_upcoming_codechef_parser_skips_pre_1970_and_accepts_lowercase_z():
    records = [
        _cc_record("Ancient Contest", iso="1969-12-31T00:00:00+00:00", duration="120"),
        _cc_record(
            "Lower Z Contest",
            iso=datetime.fromtimestamp(NOW + 3600, timezone.utc)
            .isoformat()
            .replace("+00:00", "z"),
            duration="60",
        ),
    ]
    parsed = upcoming_codechef_contests(records, NOW)
    assert [(c.site, c.name, c.start, c.duration) for c in parsed] == [
        ("CodeChef", "Lower Z Contest", NOW + 3600, 3600)
    ]


# --- Fetch unit tests (mocked HTTPSConnection) ---


@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_fetch_codechef_success(connection):
    expected = [_cc_record()]
    _mock_http(connection, {"status": "success", "future_contests": expected})

    result = fetch_codechef_contests()

    assert result == expected
    connection.assert_called_once_with("www.codechef.com", timeout=5)
    connection.return_value.request.assert_called_once_with(
        "GET",
        contests_module.CODECHEF_PATH,
        body=None,
        headers={"Accept": "application/json", "User-Agent": "rvce-cli"},
    )
    connection.return_value.close.assert_called_once()


@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_fetch_leetcode_success(connection):
    expected = [_lc_record()]
    _mock_http(connection, {"data": {"allContests": expected}})

    result = fetch_leetcode_contests()

    assert result == expected
    connection.assert_called_once_with("leetcode.com", timeout=5)
    args, kwargs = connection.return_value.request.call_args
    assert args == ("POST", "/graphql")
    assert json.loads(kwargs["body"].decode("utf-8")) == {
        "query": contests_module.LEETCODE_QUERY
    }
    assert kwargs["headers"]["Content-Type"] == "application/json"
    connection.return_value.close.assert_called_once()


@pytest.mark.parametrize(
    "fetcher",
    [fetch_contests, fetch_codechef_contests, fetch_leetcode_contests],
)
@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_fetch_http_error_and_oversized_response(connection, fetcher):
    _mock_http(connection, {}, status=503)
    with pytest.raises(ContestFetchError, match="HTTP 503"):
        fetcher()

    _mock_http(connection, b"x" * (MAX_RESPONSE_BYTES + 1), status=200)
    with pytest.raises(ContestFetchError, match="too large"):
        fetcher()

    _mock_http(connection, b"{not json", status=200)
    with pytest.raises(ValueError):
        fetcher()


@pytest.mark.parametrize(
    ("fetcher", "bad_payload"),
    [
        (fetch_contests, {"status": "FAILED", "result": []}),
        (fetch_contests, {"status": "OK", "result": "bad"}),
        (fetch_codechef_contests, {"status": "error", "future_contests": []}),
        (fetch_codechef_contests, {"status": "success", "future_contests": {}}),
        (fetch_leetcode_contests, {"errors": [{"message": "nope"}]}),
        (fetch_leetcode_contests, {"data": {"allContests": "bad"}}),
    ],
)
@patch("rvce_cli.commands.contests.HTTPSConnection")
def test_fetch_rejects_malformed_envelope(connection, fetcher, bad_payload):
    _mock_http(connection, bad_payload)
    with pytest.raises(ValueError):
        fetcher()
