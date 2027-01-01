"""Check how many upcoming classes you can miss and stay on target."""

import json
import math
from fractions import Fraction

import typer
from rich import print

from rvce_cli.core.formatting import fail

app = typer.Typer()


def classes_can_miss(attended: int, total: int, target: int) -> int:
    """Return how many classes in a row you can miss and stay at `target` percent."""
    if total <= 0:
        raise ValueError("Total classes must be greater than 0")
    if not 0 <= attended <= total:
        raise ValueError("Attended classes must be between 0 and the total")
    if not 0 < target <= 100:
        raise ValueError("Target must be between 1 and 100")

    goal = Fraction(target, 100)
    # Solve attended / (total + x) >= goal for the largest whole x.
    # The result is negative when already below target, so never go under 0.
    return max(0, math.floor(attended / goal - total))


@app.command()
def bunk(
    attended: int = typer.Option(..., help="Classes you attended."),
    total: int = typer.Option(..., help="Classes held so far."),
    target: int = typer.Option(85, help="Attendance percentage you want."),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
):
    """Check how many upcoming classes you can miss in a row.

    Example: rvce bunk --attended 40 --total 42 --target 85
    """
    try:
        can_miss = classes_can_miss(attended, total, target)
    except ValueError as e:
        fail(str(e))

    if json_output:
        typer.echo(
            json.dumps(
                {
                    "attended": attended,
                    "total": total,
                    "target": target,
                    "classes_can_miss": can_miss,
                }
            )
        )
        return

    if Fraction(attended, total) < Fraction(target, 100):
        print(
            f"You can miss 0 classes. You are below {target}%, "
            "but attending more will help!"
        )
    else:
        noun = "class" if can_miss == 1 else "classes"
        print(
            f"[green]You can miss {can_miss} {noun} in a row "
            f"and stay at or above {target}%.[/green]"
        )
