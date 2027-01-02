import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.main import app

HEADER = "subject,attended,total\n"
runner = CliRunner()


@pytest.mark.parametrize(
    ("args", "target", "maths_needed"), [([], 85, 25), (["--target", "80"], 80, 8)]
)
def test_report_multiple_subjects(tmp_path, args, target, maths_needed):
    path = tmp_path / "attendance.csv"
    path.write_text(
        HEADER + 'Maths,32,42\n"Physics, lab [A]",40,42\n', encoding="utf-8"
    )

    result = runner.invoke(app, ["report", str(path), *args])

    assert result.exit_code == 0, result.output
    lines = Text.from_ansi(result.output).plain.splitlines()
    assert any(f"target {target}%" in line for line in lines)
    assert any("Classes needed" in line for line in lines)
    cells = [[cell.strip() for cell in line.strip("│").split("│")] for line in lines]
    assert ["Maths", "76.2%", str(maths_needed)] in cells
    assert ["Physics, lab [A]", "95.2%", "0"] in cells


def test_report_missing_file(tmp_path):
    result = runner.invoke(app, ["report", str(tmp_path / "missing.csv")])

    assert result.exit_code == 1
    assert "CSV file not found" in result.output


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("subject,attended\nMaths,32\n", "Missing CSV columns: total"),
        (HEADER, "no subject rows"),
        (HEADER + "Maths,3.2,42\n", "Row 2: attended and total must be whole numbers"),
        (HEADER + "Maths,32,42\n\nPhysics,43,42\n", "Row 4: Attended classes"),
        (HEADER + "Maths,0,0\n", "Row 2: Total classes"),
        (HEADER + "Maths,32\n", "Row 2: expected 3 columns"),
        (HEADER + '"Maths,32,42\n', "Row 2: invalid CSV"),
    ],
)
def test_report_bad_csv(tmp_path, content, message):
    path = tmp_path / "attendance.csv"
    path.write_text(content, encoding="utf-8")
    result = runner.invoke(app, ["report", str(path)])

    assert result.exit_code == 1
    assert message in result.output
    assert "Attendance report" not in result.output


def test_report_near_target(tmp_path):
    path = tmp_path / "attendance.csv"
    path.write_text(HEADER + "Maths,8499,10000\n", encoding="utf-8")
    result = runner.invoke(app, ["report", str(path)])

    assert result.exit_code == 0, result.output
    assert "84.9%" in result.output
    assert "85.0%" not in result.output
