"""Calculate the average SGPA needed in remaining semesters to hit a target CGPA."""

import json
from decimal import ROUND_HALF_UP, Decimal

import typer
from rich import print

from rvce_cli.core.formatting import fail

app = typer.Typer()


def calculate_required_sgpa(
    past_sgpas: list[float], target: float, remaining: int
) -> Decimal:
    """Return average SGPA needed across `remaining` semesters to reach `target`.

    Every semester is weighted equally (credits are not considered).
    """
    if not past_sgpas:
        raise ValueError("Enter at least one past SGPA")
    if not all(0 <= s <= 10 for s in past_sgpas):
        raise ValueError("Each SGPA must be between 0 and 10")
    if not 0 <= target <= 10:
        raise ValueError("Target CGPA must be between 0 and 10")
    if remaining <= 0:
        raise ValueError("Remaining semesters must be greater than 0")

    total_semesters = len(past_sgpas) + remaining
    past_sum = sum(Decimal(str(s)) for s in past_sgpas)
    needed_total = Decimal(str(target)) * total_semesters - past_sum
    needed_avg = needed_total / remaining
    return needed_avg.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@app.command(name="required-sgpa")
def required_sgpa(
    values: list[float] = typer.Argument(..., help="Past semester SGPAs."),
    target: float = typer.Option(..., "--target", help="Target CGPA (0-10)."),
    remaining: int = typer.Option(
        ..., "--remaining", help="Number of remaining semesters."
    ),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
) -> None:
    """Calculate the average SGPA needed to hit a target CGPA.

    Example: rvce required-sgpa --target 9.0 --remaining 2 8.4 8.7 8.9
    """
    try:
        needed = calculate_required_sgpa(values, target, remaining)
    except ValueError as e:
        fail(str(e))

    reachable = needed <= Decimal("10.00")
    reached = needed <= Decimal("0.00")
    if json_output:
        typer.echo(
            json.dumps(
                {
                    "target": str(Decimal(str(target))),
                    "remaining": remaining,
                    "required_sgpa": str(max(needed, Decimal("0.00"))),
                    "reachable": reachable,
                    "already_reached": reached,
                }
            )
        )
        return

    if not reachable:
        print(
            f"[red]Target {target} is not reachable:[/red] "
            f"you would need an average SGPA of [bold]{needed}[/bold] (above 10.00)."
        )
    elif reached:
        print(
            f"[green]Target {target} is already secured![/green] "
            "Even 0.00 in remaining semesters keeps you at or above target."
        )
    else:
        noun = "semester" if remaining == 1 else "semesters"
        print(
            f"You need an average SGPA of [bold green]{needed}[/bold green] "
            f"across the next {remaining} {noun} to reach {target}."
        )
