"""Track assignments locally with stable IDs and due dates."""

import json
import os
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from rvce_cli.core.formatting import fail

app = typer.Typer(name="todo", no_args_is_help=True)


@app.callback()
def todo():
    """Track assignments. Dates use YYYY-MM-DD; completed tasks keep their IDs."""


def data_path() -> Path:
    return Path(typer.get_app_dir("rvce-cli")) / "todo.json"


def parse_due(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    except (ValueError, TypeError):
        pass
    raise ValueError("Due date must be a valid YYYY-MM-DD date")


def load_tasks(path: Path) -> list[dict]:
    try:
        content = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    try:
        tasks = json.loads(content)
        if not isinstance(tasks, list):
            raise ValueError
        ids = set()
        for task in tasks:
            if (
                not isinstance(task, dict)
                or set(task) != {"id", "title", "due", "done"}
                or type(task["id"]) is not int
                or task["id"] < 1
                or task["id"] in ids
                or not isinstance(task["title"], str)
                or not task["title"].strip()
                or type(task["done"]) is not bool
            ):
                raise ValueError
            parse_due(task["due"])
            ids.add(task["id"])
        return tasks
    except (ValueError, TypeError) as error:
        raise ValueError(f"Invalid task data in {path}; file left unchanged") from error


def save_tasks(path: Path, tasks: list[dict]) -> None:
    """Replace only after writing a complete file in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(tasks, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def deadline_label(due: str, completed: bool, today: date) -> tuple[str, str]:
    if completed:
        return "Done", "dim"
    days = (parse_due(due) - today).days
    if days < 0:
        return f"Overdue by {-days}d", "bold red"
    if days == 0:
        return "Due today", "bold yellow"
    return f"In {days}d", ""


@app.command()
def add(
    title: str = typer.Argument(..., help="Assignment name."),
    due: str = typer.Option(..., help="Due date: YYYY-MM-DD."),
):
    """Add an assignment, including one already overdue."""
    try:
        parse_due(due)
        if not title.strip():
            raise ValueError("Assignment name must not be empty")
        path = data_path()
        tasks = load_tasks(path)
        task_id = max((task["id"] for task in tasks), default=0) + 1
        tasks.append({"id": task_id, "title": title.strip(), "due": due, "done": False})
        save_tasks(path, tasks)
    except (ValueError, OSError, UnicodeError) as error:
        fail(str(error))
    typer.echo(f"Added #{task_id}: {title.strip()} (due {due})")


@app.command("list")
def list_tasks():
    """List all assignments by due date, including completed tasks."""
    try:
        tasks = load_tasks(data_path())
    except (ValueError, OSError, UnicodeError) as error:
        fail(str(error))
    if not tasks:
        typer.echo(
            'No assignments yet. Try: rvce todo add "DBMS assignment" --due YYYY-MM-DD'
        )
        return
    table = Table("ID", "Assignment", "Due", "Status", title="Assignments")
    today = date.today()
    for task in sorted(tasks, key=lambda task: (task["due"], task["id"])):
        label, style = deadline_label(task["due"], task["done"], today)
        table.add_row(
            str(task["id"]), Text(task["title"]), task["due"], label, style=style
        )
    Console().print(table)


@app.command()
def done(task_id: int = typer.Argument(..., help="Stable ID shown by todo list.")):
    """Mark an assignment complete without deleting its history."""
    try:
        path = data_path()
        tasks = load_tasks(path)
        task = next((task for task in tasks if task["id"] == task_id), None)
        if task is None:
            raise ValueError(
                f"Unknown task ID {task_id}. Use rvce todo list to see IDs"
            )
        if task["done"]:
            typer.echo(f"Task #{task_id} is already done.")
            return
        task["done"] = True
        save_tasks(path, tasks)
    except (ValueError, OSError, UnicodeError) as error:
        fail(str(error))
    typer.echo(f"Completed #{task_id}: {task['title']}")
