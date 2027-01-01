import json
from decimal import Decimal

import pytest
from typer.testing import CliRunner

from rvce_cli.commands.cgpa import calculate_cgpa
from rvce_cli.commands.weighted_cgpa import calculate_weighted_cgpa
from rvce_cli.main import app


@pytest.mark.parametrize(
    "semesters, expected",
    [
        ([(Decimal("8.4"), 20), (Decimal("9.1"), 24)], "8.78"),
        ([(Decimal("8.775"), 1)], "8.78"),
        ([(Decimal("9.0"), 12)], "9.00"),
    ],
)
def test_calculate_weighted_cgpa(semesters, expected):
    assert str(calculate_weighted_cgpa(semesters)) == expected


def test_equal_credits_match_calculate_cgpa():
    sgpas = [8.4, 9.1, 8.7, 8.9]
    semesters = [(Decimal(str(sgpa)), 20) for sgpa in sgpas]

    assert calculate_weighted_cgpa(semesters) == calculate_cgpa(sgpas)


@pytest.mark.parametrize(
    "semesters",
    [
        [],
        [(Decimal("-0.1"), 20)],
        [(Decimal("10.1"), 20)],
        [(Decimal("NaN"), 20)],
        [(Decimal("8.4"), 0)],
        [(Decimal("8.4"), -1)],
    ],
)
def test_calculate_weighted_cgpa_rejects_invalid_values(semesters):
    with pytest.raises(ValueError):
        calculate_weighted_cgpa(semesters)


def test_cli_accepts_repeated_sem_options():
    result = CliRunner().invoke(
        app,
        ["weighted-cgpa", "--sem", "8.4:20", "--sem", "9.1:24"],
    )

    assert result.exit_code == 0
    assert "Weighted CGPA: 8.78" in result.output


@pytest.mark.parametrize(
    "semester",
    ["8.4", "8.4:20:1", "not-a-grade:20", "8.4:not-credits"],
)
def test_cli_rejects_malformed_sem_values(semester):
    result = CliRunner().invoke(app, ["weighted-cgpa", "--sem", semester])

    assert result.exit_code == 1
    assert "SGPA:credits" in result.output


@pytest.mark.parametrize(
    "semester, message",
    [
        ("10.1:20", "between 0 and 10"),
        ("8.4:0", "credits must be a positive number"),
    ],
)
def test_cli_rejects_invalid_semester_values(semester, message):
    result = CliRunner().invoke(app, ["weighted-cgpa", "--sem", semester])

    assert result.exit_code == 1
    assert message in result.output


def test_cli_json_output():
    result = CliRunner().invoke(
        app,
        ["weighted-cgpa", "--sem", "8.4:20", "--sem", "9.1:24", "--json"],
    )

    assert result.exit_code == 0
    assert json.loads(result.output) == {"weighted_cgpa": "8.78"}
