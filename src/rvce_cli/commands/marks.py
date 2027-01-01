"""Calculate CIE + SEE total marks (out of 100) and letter grade."""

import json
from decimal import ROUND_HALF_UP, Decimal

import typer
from rich import print

from rvce_cli.core.formatting import fail

app = typer.Typer()

# Standard VTU / RVCE absolute grading scale (minimum total out of 100, grade).
GRADE_BANDS: tuple[tuple[int, str], ...] = (
    (90, "O"),
    (80, "A+"),
    (70, "A"),
    (60, "B+"),
    (55, "B"),
    (50, "C"),
    (40, "P"),
    (0, "F"),
)


def calculate_marks(cie: float, see: float) -> tuple[Decimal, str]:
    """Return (total_out_of_100, letter_grade) for CIE (0-50) and SEE (0-100)."""
    if not 0 <= cie <= 50:
        raise ValueError("CIE marks must be between 0 and 50")
    if not 0 <= see <= 100:
        raise ValueError("SEE marks must be between 0 and 100")

    total = (Decimal(str(cie)) + Decimal(str(see)) / 2).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    grade = next(letter for minimum, letter in GRADE_BANDS if total >= minimum)
    return total, grade


@app.command()
def marks(
    cie: float = typer.Option(..., "--cie", help="Your CIE marks (out of 50)."),
    see: float = typer.Option(..., "--see", help="Your SEE marks (out of 100)."),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
) -> None:
    """Calculate total marks (out of 100) and letter grade from CIE and SEE.

    Example: rvce marks --cie 42 --see 78
    """
    try:
        total, grade = calculate_marks(cie, see)
    except ValueError as e:
        fail(str(e))

    if json_output:
        typer.echo(
            json.dumps({"cie": cie, "see": see, "total": str(total), "grade": grade})
        )
        return

    color = "red" if grade == "F" else "bold green"
    print(f"Total: [bold]{total}[/bold]/100  |  Grade: [{color}]{grade}[/{color}]")
