import json

import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.commands import faculty
from rvce_cli.main import app


@pytest.fixture
def records():
    return [
        {
            "name": name,
            "designation": "Assistant Professor",
            "department": dept,
            "specialisation": "Example systems",
            "email": email,
            "source_url": "https://rvce.edu.in/example-test-only",
            "checked_on": "2027-01-02",
        }
        for name, dept, email in [
            ("Dr. Asha Rao", "CSE", "asha@example.invalid"),
            ("Prof. Arjun Rao", "CSE", None),
            ("Dr. Asha Sen", "ECE", "sen@example.invalid"),
        ]
    ]


@pytest.mark.parametrize(
    "query", ["asha rao", "DR. ASHA RAO", "Prof. Dr.Asha Rao", "  asha   rao  "]
)
def test_full_name_ignores_titles_and_case(records, query):
    assert faculty.search_faculty(records, query) == records[:1]


def test_partial_multiple_and_department(records):
    assert len(faculty.search_faculty(records, "rao")) == 2
    assert len(faculty.search_faculty(records, "asha")) == 2
    assert faculty.search_faculty(records, "asha", " cSe ") == records[:1]
    assert faculty.search_faculty(records, "asha", "ME") == []
    assert faculty.search_faculty(records, "Nobody") == []


@pytest.mark.parametrize("query", ["", "  ", "Dr.", "Prof", "Prof. Dr."])
def test_empty_name_rejected(records, query):
    with pytest.raises(ValueError, match="part of a faculty name"):
        faculty.search_faculty(records, query)


def test_initials_and_title_prefix():
    assert faculty.normalize_name("Dr. A.B. Rao") == "a b rao"
    assert faculty.normalize_name("Professor A B Rao") == "a b rao"
    assert faculty.normalize_name("Drake") == "drake"


def test_cli_results_and_sources(records, monkeypatch):
    monkeypatch.setattr(faculty, "load_faculty", lambda: records)
    result = CliRunner().invoke(
        app, ["faculty", "rao", "--dept", "cse"], env={"COLUMNS": "160"}
    )
    assert result.exit_code == 0
    output = Text.from_ansi(result.output).plain
    for expected in (
        "Asha Rao",
        "Arjun Rao",
        "Example systems",
        "asha@example.invalid",
        "Not published",
        "checked 2027-01-02",
        records[0]["source_url"],
    ):
        assert expected in output
    assert "Asha Sen" not in output


def test_cli_no_match_and_bad_input(records, monkeypatch):
    monkeypatch.setattr(faculty, "load_faculty", lambda: records)
    result = CliRunner().invoke(app, ["faculty", "nobody"])
    assert result.exit_code == 0
    assert "shorter name" in result.output
    assert "CSE, ECE" in result.output
    assert CliRunner().invoke(app, ["faculty", "Dr."]).exit_code == 1
    assert CliRunner().invoke(app, ["faculty", "asha", "--dept", " "]).exit_code == 1


def test_cli_literal_markup(records, monkeypatch):
    records[0]["name"] = "Dr. [red]Asha[/red] Rao"
    monkeypatch.setattr(faculty, "load_faculty", lambda: records)
    result = CliRunner().invoke(app, ["faculty", "asha"], env={"COLUMNS": "160"})
    assert result.exit_code == 0
    assert "[red]Asha[/red]" in result.output


def test_resource_loader_with_fictional_data(records, tmp_path, monkeypatch):
    directory = tmp_path / "data"
    directory.mkdir()
    (directory / "faculty.json").write_text(json.dumps(records), encoding="utf-8")
    monkeypatch.setattr(faculty, "files", lambda package: tmp_path)
    assert faculty.load_faculty() == records


def test_missing_resource_has_clear_error(monkeypatch):
    def missing():
        raise FileNotFoundError("Faculty data is missing")

    monkeypatch.setattr(faculty, "load_faculty", missing)
    result = CliRunner().invoke(app, ["faculty", "asha"])
    assert result.exit_code == 1
    assert "Faculty data is missing" in result.output


def test_empty_snapshot_and_help(monkeypatch):
    monkeypatch.setattr(faculty, "load_faculty", lambda: [])
    assert (
        "No verified faculty data"
        in CliRunner().invoke(app, ["faculty", "asha"]).output
    )
    assert CliRunner().invoke(app, ["faculty", "--help"]).exit_code == 0
