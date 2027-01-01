import json
from decimal import Decimal

import pytest
from typer.testing import CliRunner

from rvce_cli.commands.marks import calculate_marks
from rvce_cli.main import app


@pytest.mark.parametrize(
    "cie, see, expected_total, expected_grade",
    [
        (50, 100, Decimal("100.00"), "O"),
        (40, 100, Decimal("90.00"), "O"),
        (42, 78, Decimal("81.00"), "A+"),
        (40, 79.98, Decimal("79.99"), "A"),
        (35, 70, Decimal("70.00"), "A"),
        (30, 60, Decimal("60.00"), "B+"),
        (25, 60, Decimal("55.00"), "B"),
        (25, 50, Decimal("50.00"), "C"),
        (20, 40, Decimal("40.00"), "P"),
        (19, 41, Decimal("39.50"), "F"),
        (0, 0, Decimal("0.00"), "F"),
    ],
)
def test_calculate_marks_and_boundaries(cie, see, expected_total, expected_grade):
    assert calculate_marks(cie, see) == (expected_total, expected_grade)


@pytest.mark.parametrize("cie, see", [(-1, 50), (51, 50), (25, -1), (25, 101)])
def test_invalid_ranges(cie, see):
    with pytest.raises(ValueError):
        calculate_marks(cie, see)


def test_cli_output_and_json():
    res = CliRunner().invoke(app, ["marks", "--cie", "42", "--see", "78"])
    assert res.exit_code == 0
    assert "81.00" in res.output
    assert "A+" in res.output

    as_json = CliRunner().invoke(app, ["marks", "--cie", "42", "--see", "78", "--json"])
    assert as_json.exit_code == 0
    assert json.loads(as_json.output) == {
        "cie": 42.0,
        "see": 78.0,
        "total": "81.00",
        "grade": "A+",
    }
