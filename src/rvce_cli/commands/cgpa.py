"""Calculate CGPA from semester SGPAs.

This is a reference command: read it before writing your own. Note that the
logic (`calculate_cgpa`) is a plain function, separate from the CLI wrapper
(`cgpa`), which makes the logic easy to test.
"""

import json
from decimal import ROUND_HALF_UP, Decimal

import typer
from rich import print

from rvce_cli.core.formatting import fail

app = typer.Typer()


def calculate_cgpa(sgpas: list[float]) -> Decimal:
    """Return the average of the given SGPAs, rounded to 2 decimal places.

    Every semester is weighted equally (credits are not considered).
    """
    if not sgpas:
        raise ValueError("Enter at least one SGPA")
    if not all(0 <= s <= 10 for s in sgpas):
        raise ValueError("Each SGPA must be between 0 and 10")
    # Decimal, because with floats 8.775 can round down to 8.77.
    average = sum(Decimal(str(s)) for s in sgpas) / len(sgpas)
    return average.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@app.command(context_settings={"ignore_unknown_options": True})
def cgpa(
    ctx: typer.Context,
    values: list[str] = typer.Argument(..., help="SGPA of each semester."),
    sgpa: bool = typer.Option(False, "--sgpa", help="Treat the values as SGPAs."),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
):
    """Calculate your CGPA. Example: rvce cgpa --sgpa 8.4 9.1 8.7 8.9"""
    parsed: list[float] = []
    for raw in values:
        try:
            parsed.append(float(raw))
        except ValueError:
            if raw.startswith("-"):
                ctx.fail(f"No such option: {raw}")
            ctx.fail(f"Invalid value for 'VALUES...': {raw!r} is not a valid float.")
    try:
        result = calculate_cgpa(parsed)
        if json_output:
            typer.echo(json.dumps({"cgpa": str(result)}))
            return
        print(f"CGPA: [bold green]{result}[/bold green]")
    except ValueError as e:
        fail(str(e))
