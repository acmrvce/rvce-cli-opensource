"""Report attendance for multiple subjects from a CSV file."""

import csv
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from rvce_cli.commands.attendance import classes_needed
from rvce_cli.core.formatting import fail

app = typer.Typer()


def load_report(path: Path, target: int) -> list[tuple[str, float, int]]:
    """Read and validate all CSV rows before displaying a report."""
    if not 1 <= target <= 100:
        raise ValueError("Target must be between 1 and 100")

    results = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader, [])
            columns = ("subject", "attended", "total")
            missing = [name for name in columns if name not in header]
            if missing:
                raise ValueError(f"Missing CSV columns: {', '.join(missing)}")
            if any(header.count(name) > 1 for name in columns):
                raise ValueError(
                    "CSV columns subject, attended and total must be unique"
                )
            subject_col, attended_col, total_col = (header.index(n) for n in columns)

            row = reader.line_num + 1
            for fields in reader:
                if fields:
                    if len(fields) != len(header):
                        raise ValueError(f"Row {row}: expected {len(header)} columns")
                    subject = fields[subject_col].strip()
                    if not subject:
                        raise ValueError(f"Row {row}: subject is required")
                    try:
                        attended = int(fields[attended_col])
                        total = int(fields[total_col])
                    except ValueError as exc:
                        raise ValueError(
                            f"Row {row}: attended and total must be whole numbers"
                        ) from exc
                    try:
                        needed = classes_needed(attended, total, target)
                    except ValueError as exc:
                        raise ValueError(f"Row {row}: {exc}") from exc
                    percent = round(attended / total * 100, 1)
                    # Match attendance: don't round up to a target not yet met.
                    if needed and percent == target:
                        percent = target - 0.1
                    results.append((subject, percent, needed))
                row = reader.line_num + 1
        except csv.Error as exc:
            raise ValueError(f"Row {reader.line_num}: invalid CSV ({exc})") from exc

    if not results:
        raise ValueError("CSV has no subject rows")
    return results


@app.command()
def report(
    path: Path = typer.Argument(
        ..., help="CSV with subject, attended and total columns."
    ),
    target: int = typer.Option(85, help="Target attendance percentage (1-100)."),
) -> None:
    """Show attendance and classes needed for each subject in a CSV."""
    try:
        rows = load_report(path, target)
    except FileNotFoundError:
        fail(f"CSV file not found: {path}")
    except OSError as exc:
        fail(f"Could not read CSV: {exc}")
    except UnicodeDecodeError:
        fail("CSV must be UTF-8 encoded")
    except ValueError as exc:
        fail(str(exc))

    table = Table(title=f"Attendance report (target {target}%)")
    table.add_column("Subject")
    table.add_column("Current", justify="right")
    table.add_column("Classes needed", justify="right")
    for subject, percent, needed in rows:
        table.add_row(Text(subject), f"{percent:.1f}%", str(needed))
    Console().print(table)
