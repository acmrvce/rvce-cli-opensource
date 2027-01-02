"""Search an offline snapshot of official faculty work details."""

import json
import re
from importlib.resources import files

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from rvce_cli.core.formatting import fail

app = typer.Typer()


def normalize_name(name: str) -> str:
    """Ignore leading titles, punctuation in initials, case, and extra spaces."""
    name = name.casefold().strip()
    # Repeat to support combinations such as Prof. Dr. Asha Rao.
    name = re.sub(r"^(?:(?:dr|prof|professor|mr|mrs|ms)(?:\.\s*|\s+))+", "", name)
    return " ".join(name.replace(".", " ").split())


def load_faculty() -> list[dict]:
    resource = files("rvce_cli").joinpath("data", "faculty.json")
    return json.loads(resource.read_text(encoding="utf-8"))


def search_faculty(
    records: list[dict], name: str, dept: str | None = None
) -> list[dict]:
    query = normalize_name(name)
    if not query or query in {"dr", "prof", "professor", "mr", "mrs", "ms"}:
        raise ValueError("Enter part of a faculty name, not just a title")
    department = dept.strip().casefold() if dept is not None else None
    if department == "":
        raise ValueError("Department must not be empty; use a code such as CSE")
    return sorted(
        (
            record
            for record in records
            if query in normalize_name(record["name"])
            and (department is None or record["department"].casefold() == department)
        ),
        key=lambda record: (normalize_name(record["name"]), record["department"]),
    )


@app.command()
def faculty(
    name: str = typer.Argument(
        ..., help="Full or partial name; quote names with spaces."
    ),
    dept: str | None = typer.Option(None, help="Department code, e.g. CSE."),
):
    """Find official work details in a bundled snapshot (no network request)."""
    try:
        records = load_faculty()
        matches = search_faculty(records, name, dept)
    except (ValueError, OSError) as error:
        fail(str(error))
    if not records:
        typer.echo("No verified faculty data is bundled yet.")
        return
    if not matches:
        typer.echo("No matching faculty. Try a shorter name or remove --dept.")
        typer.echo(
            "Bundled departments: "
            + ", ".join(sorted({r["department"] for r in records}))
        )
        return
    table = Table("Name", "Designation", "Dept", "Specialisation", "Official email")
    fields = ("name", "designation", "department", "specialisation", "email")
    for record in matches:
        table.add_row(*(Text(record.get(field) or "Not published") for field in fields))
    console = Console()
    console.print(table)
    console.print("Offline snapshot; check the official page for updates.")
    for record in matches:
        console.print(Text(f"{record['name']} — checked {record['checked_on']}"))
        # Repeat contact details outside the table for narrow terminals and copying.
        console.print(Text("Email: " + (record.get("email") or "Not published")))
        console.print(Text(record["source_url"], style=f"link {record['source_url']}"))
