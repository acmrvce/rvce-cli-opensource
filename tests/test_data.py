"""Tests for rvce_cli.core.data dataset loading and validation helpers."""

from __future__ import annotations

import importlib.resources
import json
from datetime import date, datetime
from pathlib import Path

import pytest
import typer
from rich.text import Text

from rvce_cli.core import data as data_mod
from rvce_cli.core.data import (
    DEFAULT_STALE_DAYS,
    Dataset,
    format_staleness_warning,
    is_stale,
    load_dataset,
    parse_checked_at,
    validate_dataset,
    validate_official_url,
    warn_if_stale,
)


def _plain(text: str) -> str:
    return " ".join(Text.from_ansi(text).plain.split())


def _compact(text: str) -> str:
    return "".join(Text.from_ansi(text).plain.split())


class TestValidateOfficialUrl:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("https://rvce.edu.in", "https://rvce.edu.in"),
            (
                "https://rvce.edu.in/department/cse",
                "https://rvce.edu.in/department/cse",
            ),
            ("https://www.rvce.edu.in/faculty", "https://www.rvce.edu.in/faculty"),
            (
                "https://academics.rvce.edu.in/cal.pdf",
                "https://academics.rvce.edu.in/cal.pdf",
            ),
            (
                "  https://RVCE.EDU.IN/department/ise  ",
                "https://RVCE.EDU.IN/department/ise",
            ),
        ],
    )
    def test_valid_urls(self, raw: str, expected: str) -> None:
        assert validate_official_url(raw) == expected

    @pytest.mark.parametrize(
        "raw",
        [
            "https://rvce.ac.in/cse",
            "https://www.rvce.ac.in/",
        ],
    )
    def test_rejects_rvce_ac_in_with_hint(self, raw: str) -> None:
        with pytest.raises(ValueError) as exc_info:
            validate_official_url(raw)
        message = str(exc_info.value)
        assert "rvce.ac.in" in message
        assert "rvce.edu.in" in message

    @pytest.mark.parametrize(
        "raw",
        [
            "http://rvce.edu.in/",
            "https://evil-rvce.edu.in/",
            "https://rvce.edu.in.evil.com/",
            "https://rvce.edu.in@evil.com/",
            "https://user:pass@rvce.edu.in/",
            "https://rvce.edu.in./faculty",
            "https://.rvce.edu.in/faculty",
            "https://sub..rvce.edu.in/faculty",
            "https://rvce.edu.in/my page",
            "https://rvce.edu.in/a\tb",
            "",
            "   ",
            123,
            None,
        ],
    )
    def test_rejects_invalid_urls(self, raw: object) -> None:
        with pytest.raises(ValueError):
            validate_official_url(raw)


class TestParseCheckedAt:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("2027-01-02", date(2027, 1, 2)),
            ("2024-02-29", date(2024, 2, 29)),
        ],
    )
    def test_valid_dates(self, raw: str, expected: date) -> None:
        assert parse_checked_at(raw) == expected

    @pytest.mark.parametrize(
        "raw",
        [
            "20270102",
            "2027-1-2",
            "2027/01/02",
            "2027-02-30",
            " 2027-01-02 ",
            "2027-01-02\n",
            20270102,
            None,
        ],
    )
    def test_rejects_invalid_dates(self, raw: object) -> None:
        with pytest.raises(ValueError):
            parse_checked_at(raw)


class TestValidateDataset:
    def test_valid_multi_entry_dataset(self) -> None:
        raw_entry_1 = {
            "name": "Alice",
            "department": "CSE",
            "source_url": "  https://rvce.edu.in/department/cse  ",
            "checked_at": "2026-08-01",
        }
        raw_entry_2 = {
            "name": "Bob",
            "department": "ISE",
            "source_url": "https://www.rvce.edu.in/department/ise",
            "checked_at": "2026-10-15",
        }
        raw_entry_3 = {
            "name": "Carol",
            "department": "CSE",
            "source_url": "https://rvce.edu.in/department/cse",
            "checked_at": "2026-09-01",
        }
        payload = {
            "official_url": "https://rvce.edu.in/faculty",
            "entries": [raw_entry_1, raw_entry_2, raw_entry_3],
        }

        dataset = validate_dataset(payload, name="faculty")

        assert dataset.name == "faculty"
        assert len(dataset.entries) == 3
        assert dataset.entries[0]["name"] == "Alice"
        assert dataset.entries[0]["department"] == "CSE"
        assert dataset.entries[0]["source_url"] == "https://rvce.edu.in/department/cse"
        assert dataset.entries[0]["checked_at"] == "2026-08-01"
        # Caller input dict must not be mutated.
        assert raw_entry_1["source_url"] == "  https://rvce.edu.in/department/cse  "
        assert dataset.oldest_checked_at == date(2026, 8, 1)
        assert dataset.latest_checked_at == date(2026, 10, 15)
        assert dataset.source_urls == (
            "https://rvce.edu.in/department/cse",
            "https://www.rvce.edu.in/department/ise",
        )

    def test_valid_empty_dataset(self) -> None:
        dataset = validate_dataset({"entries": []}, name="empty")

        assert isinstance(dataset, Dataset)
        assert dataset.entries == []
        assert dataset.oldest_checked_at is None
        assert dataset.latest_checked_at is None
        assert dataset.source_urls == ()
        assert dataset.is_stale(today=date(2027, 1, 2)) is False

    @pytest.mark.parametrize(
        "payload",
        [
            [],
            "not-a-dict",
            {},
            {"entries": "not-a-list"},
            {"entries": ["not-a-dict"]},
            {"entries": [{"checked_at": "2027-01-02"}]},
            {
                "entries": [
                    {
                        "source_url": "https://rvce.ac.in/cse",
                        "checked_at": "2027-01-02",
                    }
                ]
            },
            {"entries": [{"source_url": "https://rvce.edu.in/cse"}]},
            {
                "entries": [
                    {
                        "source_url": "https://rvce.edu.in/cse",
                        "checked_at": "20270102",
                    }
                ]
            },
            {"official_url": "https://rvce.ac.in/", "entries": []},
        ],
    )
    def test_rejects_invalid_datasets(self, payload: object) -> None:
        with pytest.raises(ValueError):
            validate_dataset(payload, name="bad")


class TestStaleness:
    def test_is_stale_boundaries(self) -> None:
        today = date(2027, 1, 2)
        assert is_stale(date(2027, 1, 2), today=today) is False
        assert (
            is_stale(
                date.fromordinal(today.toordinal() - DEFAULT_STALE_DAYS), today=today
            )
            is False
        )
        assert (
            is_stale(
                date.fromordinal(today.toordinal() - DEFAULT_STALE_DAYS - 1),
                today=today,
            )
            is True
        )
        assert is_stale(date(2027, 1, 7), today=today) is False

    def test_custom_max_age_days(self) -> None:
        today = date(2027, 1, 2)
        checked = date.fromordinal(today.toordinal() - 91)
        assert is_stale(checked, today=today, max_age_days=90) is True
        assert is_stale(checked, today=today, max_age_days=91) is False

    def test_dataset_is_stale(self) -> None:
        dataset = validate_dataset(
            {
                "entries": [
                    {
                        "source_url": "https://rvce.edu.in/a",
                        "checked_at": "2026-06-01",
                    },
                    {
                        "source_url": "https://rvce.edu.in/b",
                        "checked_at": "2026-12-01",
                    },
                ]
            },
            name="faculty",
        )
        assert dataset.is_stale(today=date(2027, 1, 2)) is True
        assert dataset.is_stale(today=date(2026, 10, 1)) is False

    @pytest.mark.parametrize("bad_max_age", [-1, True, False])
    def test_rejects_invalid_max_age_days(self, bad_max_age: int | bool) -> None:
        with pytest.raises(ValueError):
            is_stale(date(2026, 1, 1), today=date(2027, 1, 2), max_age_days=bad_max_age)

    def test_rejects_datetime_objects(self) -> None:
        with pytest.raises(ValueError):
            is_stale(datetime(2026, 1, 1, 12, 0), today=date(2027, 1, 2))
        with pytest.raises(ValueError):
            is_stale(date(2026, 1, 1), today=datetime(2027, 1, 2, 12, 0))

    def test_format_staleness_warning(self) -> None:
        today = date(2027, 1, 2)
        assert format_staleness_warning(date(2026, 12, 1), today=today) is None

        msg = format_staleness_warning(
            date(2026, 1, 1),
            source_url="https://rvce.edu.in/calendar",
            today=today,
        )
        assert msg is not None
        assert "2026-01-01" in msg
        assert "366" in msg
        assert "https://rvce.edu.in/calendar" in msg

    def test_warn_if_stale_writes_only_to_stderr(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        today = date(2027, 1, 2)
        assert warn_if_stale(None, today=today) is False
        assert warn_if_stale(date(2026, 12, 1), today=today) is False
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == ""

        warned = warn_if_stale(
            date(2026, 1, 1),
            source_url="https://rvce.edu.in/[calendar]",
            today=today,
        )
        assert warned is True
        captured = capsys.readouterr()
        assert captured.out == ""
        err = _plain(captured.err)
        assert "Warning:" in err
        assert "2026-01-01" in err
        assert "https://rvce.edu.in/[calendar]" in _compact(captured.err)


class TestLoadDataset:
    def test_load_from_explicit_path(self, tmp_path: Path) -> None:
        file_path = tmp_path / "faculty.json"
        file_path.write_text(
            json.dumps(
                {
                    "entries": [
                        {
                            "name": "Alice",
                            "source_url": "https://rvce.edu.in/cse",
                            "checked_at": "2027-01-02",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )

        dataset = load_dataset("faculty", path=file_path)
        assert dataset.name == "faculty"
        assert len(dataset.entries) == 1
        assert dataset.oldest_checked_at == date(2027, 1, 2)

    @pytest.mark.parametrize("name", ["faculty", "faculty.json"])
    def test_load_from_packaged_data(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
    ) -> None:
        (tmp_path / "faculty.json").write_text(
            json.dumps(
                {
                    "entries": [
                        {
                            "name": "Bob",
                            "source_url": "https://rvce.edu.in/ise",
                            "checked_at": "2027-01-02",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(
            importlib.resources,
            "files",
            lambda pkg: tmp_path if pkg == "rvce_cli.data" else None,
        )

        dataset = load_dataset(name)
        assert dataset.name == name
        assert dataset.entries[0]["name"] == "Bob"

    def test_missing_file_fails_to_stderr(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        missing = tmp_path / "missing.json"
        with pytest.raises(typer.Exit) as exc_info:
            load_dataset("missing", path=missing)
        assert exc_info.value.exit_code == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "missing.json" in _compact(captured.err)

    def test_directory_path_fails_to_stderr(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(typer.Exit) as exc_info:
            load_dataset("dir", path=tmp_path)
        assert exc_info.value.exit_code == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "Error:" in _plain(captured.err)

    def test_invalid_utf8_fails_to_stderr(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        bad_file = tmp_path / "bad-utf8.json"
        bad_file.write_bytes(b"\xff\xfe{}")
        with pytest.raises(typer.Exit) as exc_info:
            load_dataset("bad-utf8", path=bad_file)
        assert exc_info.value.exit_code == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "bad-utf8.json" in _compact(captured.err)

    def test_broken_json_fails_to_stderr(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        bad_file = tmp_path / "broken.json"
        bad_file.write_text("{not json", encoding="utf-8")
        with pytest.raises(typer.Exit) as exc_info:
            load_dataset("broken", path=bad_file)
        assert exc_info.value.exit_code == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "broken.json" in _compact(captured.err)

    def test_schema_violation_fails_to_stderr(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        bad_file = tmp_path / "wrong-domain.json"
        bad_file.write_text(
            json.dumps(
                {
                    "entries": [
                        {
                            "source_url": "https://rvce.ac.in/cse",
                            "checked_at": "2027-01-02",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(typer.Exit) as exc_info:
            load_dataset("wrong-domain", path=bad_file)
        assert exc_info.value.exit_code == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "wrong-domain.json" in _compact(captured.err)
        assert "rvce.ac.in" in _plain(captured.err)

    @pytest.mark.parametrize(
        "bad_name",
        [
            "../config.py",
            "sub/file.json",
            "a\\b.json",
            "",
            "   ",
        ],
    )
    def test_path_traversal_names_fail_to_stderr(
        self, bad_name: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(typer.Exit) as exc_info:
            load_dataset(bad_name)
        assert exc_info.value.exit_code == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "Invalid dataset name" in _plain(captured.err)

    def test_packaged_missing_dataset_fails_to_stderr(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(
            data_mod.importlib.resources,
            "files",
            lambda pkg: tmp_path if pkg == "rvce_cli.data" else None,
        )
        with pytest.raises(typer.Exit) as exc_info:
            load_dataset("nonexistent")
        assert exc_info.value.exit_code == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "nonexistent" in _plain(captured.err)
