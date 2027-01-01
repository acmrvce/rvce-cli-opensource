"""Count days remaining until (or elapsed since) a given ISO date."""

import json
from datetime import date

import typer
from rich import print

from rvce_cli.core.formatting import fail

app = typer.Typer()


def days_until(target_date: str, today: date | None = None) -> int:
    """Return whole days from `today` to ISO date `target_date`.

    Positive values mean the date is in the future, 0 means today, and
    negative values mean the date was in the past.
    """
    try:
        target = date.fromisoformat(target_date)
    except ValueError as exc:
        raise ValueError(
            f"Invalid date {target_date!r}. Use ISO format YYYY-MM-DD."
        ) from exc
    current = date.today() if today is None else today
    return (target - current).days


@app.command()
def countdown(
    target_date: str = typer.Argument(..., help="Target date in YYYY-MM-DD format."),
    label: str = typer.Option("", "--label", help="Optional label for the event."),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
) -> None:
    """Show days remaining until a date. Past dates report 'X days ago'.

    Example: rvce countdown 2027-05-10 --label "Sem exams"
    """
    try:
        days = days_until(target_date)
    except ValueError as e:
        fail(str(e))

    prefix = f"{label}: " if label else ""
    if json_output:
        typer.echo(
            json.dumps({"date": target_date, "label": label or None, "days": days})
        )
        return

    if days == 0:
        print(f"{prefix}[bold green]Today ({target_date})![/bold green]")
    elif days > 0:
        noun = "day" if days == 1 else "days"
        print(
            f"{prefix}[bold green]{days} {noun} remaining[/bold green] ({target_date})."
        )
    else:
        ago = abs(days)
        noun = "day" if ago == 1 else "days"
        print(f"{prefix}[yellow]{ago} {noun} ago[/yellow] ({target_date}).")
