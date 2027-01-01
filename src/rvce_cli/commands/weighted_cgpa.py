from decimal import InvalidOperation, ROUND_HALF_UP, Decimal
import json
import typer
from rich import print
from rvce_cli.core.formatting import fail

app = typer.Typer()


def calculate_weighted_cgpa(inputs: list[tuple[Decimal, int]]) -> Decimal:
    # the tuple is of the form (grade_points, credits)
    # check for invalid inputs
    if not inputs:
        raise ValueError("Enter at least one semester's grade points and credits")
    if not all(i[0].is_finite() and 0 <= i[0] <= 10 for i in inputs):
        raise ValueError("Each semester's grade points must be between 0 and 10")
    if not all(0 < i[1] for i in inputs):
        raise ValueError("Each semester's credits must be a positive number")

    # calculate total credits and total weighted points
    total_credits = sum(i[1] for i in inputs)
    total_weighted_points = sum(i[0] * i[1] for i in inputs)
    unrounded_sgpa = total_weighted_points / total_credits

    # round to 2 decimal places using ROUND_HALF_UP
    rounded_sgpa = unrounded_sgpa.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return rounded_sgpa


def _parse_semester(value: str) -> tuple[Decimal, int]:
    parts = value.split(":")
    if len(parts) != 2:
        raise ValueError("Each --sem value must use SGPA:credits format, e.g. 8.4:20")

    try:
        return Decimal(parts[0]), int(parts[1])
    except (InvalidOperation, ValueError) as e:
        raise ValueError(
            "Each --sem value must use SGPA:credits format, e.g.--sem 8.4:20"
        ) from e


@app.command()
def weighted_cgpa(
    semesters: list[str] = typer.Option(
        [],
        "--sem",
        help="Semester SGPA and credits as SGPA:credits; repeat for each semester.",
    ),
    json_output: bool = typer.Option(False, "--json", help="Output result as JSON."),
):
    """Calculate your weighted CGPA.

    Example: rvce weighted-cgpa --sem 8.4:20 --sem 9.1:24
    """
    try:
        inputs = [_parse_semester(value) for value in semesters]
        result = calculate_weighted_cgpa(inputs)
        if json_output:
            typer.echo(json.dumps({"weighted_cgpa": str(result)}))
            return
        print(f"Weighted CGPA: [bold green]{result}[/bold green]")
    except ValueError as e:
        fail(str(e))
