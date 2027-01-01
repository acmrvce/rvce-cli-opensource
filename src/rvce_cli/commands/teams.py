"""Split names into randomly assigned teams."""

import random
from typing import Optional

import typer

from rvce_cli.core.formatting import fail

app = typer.Typer()


def split_teams(
    names: list[str], size: int, seed: Optional[int] = None
) -> list[list[str]]:
    """Shuffle a copy of the names and group them, with a smaller final team."""
    if size < 1:
        raise ValueError("Team size must be at least 1")
    if not names:
        raise ValueError("Enter at least one name")
    shuffled = names.copy()
    random.Random(seed).shuffle(shuffled)
    return [shuffled[i : i + size] for i in range(0, len(shuffled), size)]


@app.command()
def teams(
    names: list[str] = typer.Argument(..., help="Names to split into teams."),
    size: int = typer.Option(..., "--size", help="Maximum number of people per team."),
    seed: Optional[int] = typer.Option(
        None, "--seed", help="Use the same seed to reproduce teams."
    ),
):
    """Split names into random teams. The last team may be smaller."""
    try:
        for number, team in enumerate(split_teams(names, size, seed), start=1):
            typer.echo(f"Team {number}: {', '.join(team)}")
    except ValueError as e:
        fail(str(e))
