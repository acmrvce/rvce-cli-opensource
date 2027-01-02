import json
from datetime import date
from pathlib import Path

import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.commands import todo
from rvce_cli.main import app


@pytest.fixture(autouse=True)
def storage(tmp_path, monkeypatch):
    monkeypatch.setattr(todo.typer, "get_app_dir", lambda name: str(tmp_path / name))
    monkeypatch.chdir(tmp_path)
    return tmp_path / "rvce-cli" / "todo.json"


def invoke(*args):
    return CliRunner().invoke(app, ["todo", *args], env={"COLUMNS": "120"})


def test_empty_and_discovery(storage):
    assert invoke("--help").exit_code == 0
    assert "No assignments yet" in invoke("list").output
    assert not storage.exists()
    for command in ("add", "list", "done"):
        assert invoke(command, "--help").exit_code == 0


def test_lifecycle_and_stable_ids(storage):
    assert invoke("add", "Later", "--due", "2027-02-10").exit_code == 0
    assert invoke("add", "[red]Earlier[/red]", "--due", "2027-01-01").exit_code == 0
    output = Text.from_ansi(invoke("list").output).plain
    assert output.index("[red]Earlier[/red]") < output.index("Later")
    assert invoke("done", "2").exit_code == 0
    before = storage.read_bytes()
    assert "already done" in invoke("done", "2").output
    assert storage.read_bytes() == before
    assert invoke("add", "Third", "--due", "2027-02-11").exit_code == 0
    tasks = json.loads(storage.read_text(encoding="utf-8"))
    assert [task["id"] for task in tasks] == [1, 2, 3]
    assert [task["done"] for task in tasks] == [False, True, False]
    assert "Done" in invoke("list").output
    assert not Path("todo.json").exists()


@pytest.mark.parametrize("due", ["2027-02-29", "20270101", "2027-W01-1", "bad"])
def test_invalid_dates_do_not_write(due, storage):
    result = invoke("add", "Exam", "--due", due)
    assert result.exit_code == 1
    assert "YYYY-MM-DD" in result.output
    assert not storage.exists()


def test_empty_title_and_unknown_id(storage):
    assert invoke("add", " ", "--due", "2027-01-01").exit_code == 1
    result = invoke("done", "99")
    assert result.exit_code == 1
    assert "Unknown task ID" in result.output
    assert not storage.exists()


@pytest.mark.parametrize(
    "content",
    [
        b"{",
        b"{}",
        b"[1]",
        b"\xff",
        b'[{"id": 1}]',
        json.dumps([{"id": 1, "title": "A", "due": "bad", "done": False}]).encode(),
        json.dumps(
            [{"id": True, "title": "A", "due": "2027-01-01", "done": False}]
        ).encode(),
        json.dumps(
            [{"id": 1, "title": "A", "due": "2027-01-01", "done": False}] * 2
        ).encode(),
    ],
)
def test_corrupt_data_never_overwritten(content, storage):
    storage.parent.mkdir()
    storage.write_bytes(content)
    for args in [("list",), ("add", "New", "--due", "2027-01-01"), ("done", "1")]:
        assert invoke(*args).exit_code == 1
        assert storage.read_bytes() == content


@pytest.mark.parametrize(
    "due,done,label,style",
    [
        ("2027-01-01", False, "Overdue by 1d", "bold red"),
        ("2027-01-02", False, "Due today", "bold yellow"),
        ("2027-01-03", False, "In 1d", ""),
        ("2027-01-01", True, "Done", "dim"),
    ],
)
def test_deadline_labels(due, done, label, style):
    assert todo.deadline_label(due, done, date(2027, 1, 2)) == (label, style)


def test_failed_replace_preserves_file(storage, monkeypatch):
    assert invoke("add", "Original", "--due", "2027-01-01").exit_code == 0
    before = storage.read_bytes()

    def blocked(*args):
        raise PermissionError("Cannot replace task file")

    monkeypatch.setattr(Path, "replace", blocked)
    result = invoke("done", "1")
    assert result.exit_code == 1
    assert "Cannot replace task file" in result.output
    assert storage.read_bytes() == before
    assert list(storage.parent.iterdir()) == [storage]


def test_table_deadlines_and_leap_date(storage, monkeypatch):
    class Today(date):
        @classmethod
        def today(cls):
            return cls(2028, 2, 29)

    monkeypatch.setattr(todo, "date", Today)
    for title, due in [
        ("Tomorrow", "2028-03-01"),
        ("Today", "2028-02-29"),
        ("Yesterday", "2028-02-28"),
    ]:
        assert invoke("add", title, "--due", due).exit_code == 0
    result = invoke("list")
    assert result.exit_code == 0
    output = Text.from_ansi(result.output).plain
    assert output.index("Yesterday") < output.index("Today") < output.index("Tomorrow")
    for label in ("Overdue by 1d", "Due today", "In 1d"):
        assert label in output


def test_unreadable_storage_gives_clear_error(storage):
    storage.mkdir(parents=True)
    result = invoke("list")
    assert result.exit_code == 1
    assert "Error:" in result.output
    assert storage.is_dir()
