"""Forecast whether you can still reach your attendance target."""

import json
import math
from fractions import Fraction
from typing import NamedTuple

import typer
from rich import print

from rvce_cli.core.formatting import fail

app = typer.Typer()


class ForecastResult(NamedTuple):
    best_percent: float
    reachable: bool
    must_attend: int | None


def forecast_attendance(
    attended: int, total: int, remaining: int, target: int
) -> ForecastResult:
    """Return best possible attendance and minimum remaining classes to attend."""
    if total <= 0:
        raise ValueError("Total classes must be greater than 0")
    if not 0 <= attended <= total:
        raise ValueError("Attended classes must be between 0 and the total")
    if remaining < 0:
        raise ValueError("Remaining classes must be 0 or greater")
    if not 0 < target <= 100:
        raise ValueError("Target must be between 1 and 100")

    final_total = total + remaining
    best_attended = attended + remaining
    goal = Fraction(target, 100)
    best_frac = Fraction(best_attended, final_total)
    best_percent = round(float(best_frac) * 100, 1)

    if best_frac < goal:
        if best_percent == target:
            best_percent = target - 0.1
        return ForecastResult(
            best_percent=best_percent, reachable=False, must_attend=None
        )

    needed = max(0, math.ceil(goal * final_total - attended))
    return ForecastResult(best_percent=best_percent, reachable=True, must_attend=needed)


@app.command()
def forecast(
    attended: int = typer.Option(..., help="Classes you attended."),
    total: int = typer.Option(..., help="Classes held so far."),
    remaining: int = typer.Option(..., help="Classes remaining this semester."),
    target: int = typer.Option(
        85,
        help="Attendance percentage you want. Range: 1-100 (inclusive). Default: 85.",
    ),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
) -> None:
    """Check if you can still reach your attendance target with classes remaining.

    Example: rvce forecast --attended 32 --total 42 --remaining 20 --target 85
    """
    try:
        res = forecast_attendance(attended, total, remaining, target)
    except ValueError as e:
        fail(str(e))

    if json_output:
        typer.echo(
            json.dumps(
                {
                    "attended": attended,
                    "total": total,
                    "remaining": remaining,
                    "target": target,
                    "best_percent": res.best_percent,
                    "reachable": res.reachable,
                    "must_attend": res.must_attend,
                }
            )
        )
        return

    best = f"Best possible: [bold]{res.best_percent:.1f}%[/bold]  |  "
    if not res.reachable:
        print(best + f"[red]{target}% is out of reach.[/red]")
    elif res.must_attend == 0:
        print(
            best + "[green]You are already safe — you can skip all "
            f"{remaining} remaining classes.[/green]"
        )
    else:
        noun = "class" if res.must_attend == 1 else "classes"
        print(
            best
            + f"You must attend at least [bold green]{res.must_attend}[/bold green] "
            f"of the remaining {remaining} {noun} to reach {target}%."
        )
