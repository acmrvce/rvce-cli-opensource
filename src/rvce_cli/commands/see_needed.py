"""Calculate minimum SEE marks (out of 100) needed for a target total."""

import json
import math

import typer
from rich import print

from rvce_cli.core.formatting import fail

app = typer.Typer()


def calculate_see_needed(
    cie: float, target: float, min_see: float | None = None
) -> int:
    """Return minimum whole SEE marks (out of 100, scaled to 50) for `target`.

    If `min_see` is provided, the returned mark is at least `ceil(min_see)`.
    """
    if not 0 <= cie <= 50:
        raise ValueError("CIE marks must be between 0 and 50")
    if not 0 <= target <= 100:
        raise ValueError("Target total must be between 0 and 100")
    if min_see is not None and not 0 <= min_see <= 100:
        raise ValueError("Minimum SEE marks must be between 0 and 100")

    raw_needed = (target - cie) * 2
    needed = math.ceil(raw_needed)
    if min_see is not None:
        needed = max(needed, math.ceil(min_see))
    return needed


@app.command(name="see-needed")
def see_needed(
    cie: float = typer.Option(..., "--cie", help="Your CIE marks (out of 50)."),
    target: float = typer.Option(
        ..., "--target", help="Target total marks (out of 100)."
    ),
    min_see: float | None = typer.Option(
        None,
        "--min-see",
        help="Optional minimum passing SEE mark (out of 100).",
    ),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
) -> None:
    """Calculate minimum SEE marks (out of 100, scaled to 50) for a target total.

    Example: rvce see-needed --cie 42 --target 80
    """
    try:
        needed = calculate_see_needed(cie, target, min_see=min_see)
    except ValueError as e:
        fail(str(e))

    reachable = needed <= 100
    already_reached = needed <= 0
    if json_output:
        typer.echo(
            json.dumps(
                {
                    "cie": cie,
                    "target": target,
                    "min_see": min_see,
                    "see_needed": max(needed, 0),
                    "reachable": reachable,
                    "already_reached": already_reached,
                }
            )
        )
        return

    if not reachable:
        print(
            f"[red]Target {target:g} is not reachable:[/red] "
            f"you would need [bold]{needed}/100[/bold] in SEE."
        )
    elif already_reached:
        print(
            f"[green]Target {target:g} is already reached[/green] "
            f"with CIE {cie:g}/50 alone."
        )
    else:
        print(
            f"You need at least [bold green]{needed}/100[/bold green] in SEE "
            f"to reach a total of {target:g}/100."
        )
