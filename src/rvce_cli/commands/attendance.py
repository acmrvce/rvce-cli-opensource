"""Check your attendance and how many classes you need to reach a target."""

import json
import math
from fractions import Fraction

import typer
from rich import print

from rvce_cli.core.config import get_config_value
from rvce_cli.core.formatting import fail

app = typer.Typer()


def classes_needed(attended: int, total: int, target: int) -> int:
    """Return how many classes in a row you must attend to reach `target` percent."""
    if total <= 0:
        raise ValueError("Total classes must be greater than 0")
    if not 0 <= attended <= total:
        raise ValueError("Attended classes must be between 0 and the total")
    if not 0 < target <= 100:
        raise ValueError("Target must be between 1 and 100")

    goal = Fraction(target, 100)
    if Fraction(attended, total) >= goal:
        return 0
    if goal == 1:
        raise ValueError("100% is no longer possible once you have missed a class")
    # Solve (attended + x) / (total + x) >= goal for the smallest whole x.
    return math.ceil((goal * total - attended) / (1 - goal))


@app.command()
def attendance(
    attended: int = typer.Option(..., help="Classes you attended."),
    total: int = typer.Option(..., help="Classes held so far."),
    target: int | None = typer.Option(
        None,
        show_default=False,
        help=("Attendance percentage you want. Range: 1-100 (inclusive). Default: 85."),
    ),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
):
    """Check your attendance against a target percentage.

    Example: rvce attendance --attended 32 --total 42 --target 85"""
    if target is None:
        target = get_config_value("attendance", "target", int, 85)

    try:
        needed = classes_needed(attended, total, target)
    except ValueError as e:
        fail(str(e))

    percent = round(attended / total * 100, 1)
    # Round down only when rounding to tenths would falsely show the target.
    if needed and percent == target:
        percent = target - 0.1

    if json_output:
        typer.echo(
            json.dumps(
                {
                    "attended": attended,
                    "total": total,
                    "target": target,
                    "current_percent": percent,
                    "classes_needed": needed,
                }
            )
        )
        return

    current = f"Current: [bold]{percent:.1f}%[/bold]  |  "
    if needed == 0:
        margin = round((attended / total) * 100 - target, 1)
        if margin > 0:
            print(current + f"[green]You are {margin}% above {target}%.[/green]")
        else:
            print(current + f"[green]You are at or above {target}%.[/green]")
    else:
        noun = "class" if needed == 1 else "classes"
        print(
            current + f"You need to attend the next {needed} {noun} to reach {target}%."
        )
