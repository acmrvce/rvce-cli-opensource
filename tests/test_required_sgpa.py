import json
from decimal import Decimal

import pytest
from typer.testing import CliRunner

from rvce_cli.commands.required_sgpa import calculate_required_sgpa
from rvce_cli.main import app


@pytest.mark.parametrize(
    "past, target, remaining, expected",
    [
        ([8.4, 8.7, 8.9], 9.0, 2, Decimal("9.50")),
        ([8.0, 8.0], 9.5, 1, Decimal("12.50")),  # impossible
        ([9.5, 9.5], 6.0, 1, Decimal("-1.00")),  # already reached
        ([9.0, 9.0], 9.0, 1, Decimal("9.00")),
    ],
)
def test_calculate_required_sgpa(past, target, remaining, expected):
    assert calculate_required_sgpa(past, target, remaining) == expected


@pytest.mark.parametrize(
    "past, target, remaining",
    [
        ([], 9.0, 2),
        ([11.0], 9.0, 2),
        ([8.0], 10.5, 2),
        ([8.0], 9.0, 0),
    ],
)
def test_calculate_required_sgpa_invalid(past, target, remaining):
    with pytest.raises(ValueError):
        calculate_required_sgpa(past, target, remaining)


def test_cli_normal_impossible_and_reached():
    ok = CliRunner().invoke(
        app,
        ["required-sgpa", "--target", "9.0", "--remaining", "2", "8.4", "8.7", "8.9"],
    )
    assert ok.exit_code == 0
    assert "9.50" in ok.output

    impossible = CliRunner().invoke(
        app, ["required-sgpa", "--target", "9.5", "--remaining", "1", "8.0", "8.0"]
    )
    assert impossible.exit_code == 0
    assert "not reachable" in impossible.output
    assert "12.50" in impossible.output

    secured = CliRunner().invoke(
        app, ["required-sgpa", "--target", "6.0", "--remaining", "1", "9.5", "9.5"]
    )
    assert secured.exit_code == 0
    assert "already secured" in secured.output


def test_cli_json():
    res = CliRunner().invoke(
        app,
        [
            "required-sgpa",
            "--target",
            "9.0",
            "--remaining",
            "2",
            "--json",
            "8.4",
            "8.7",
            "8.9",
        ],
    )
    assert res.exit_code == 0
    data = json.loads(res.output)
    assert data["required_sgpa"] == "9.50"
    assert data["reachable"] is True
    assert data["already_reached"] is False
