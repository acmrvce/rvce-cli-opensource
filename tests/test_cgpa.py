import json

import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.commands.cgpa import calculate_cgpa
from rvce_cli.main import app


@pytest.mark.parametrize(
    "sgpas, expected",
    [
        ([8.4, 9.1, 8.7, 8.9], "8.78"),
        ([9.0], "9.00"),
        ([0, 10], "5.00"),
        ([8.7, 8.75], "8.73"),
    ],
)
def test_calculate_cgpa(sgpas, expected):
    assert str(calculate_cgpa(sgpas)) == expected


@pytest.mark.parametrize(
    "bad", [[], [-1], [10.1], [8, 15], [float("nan")], [float("inf")], [float("-inf")]]
)
def test_invalid_input_raises(bad):
    with pytest.raises(ValueError):
        calculate_cgpa(bad)


def test_cli():
    result = CliRunner().invoke(app, ["cgpa", "--sgpa", "8.4", "9.1", "8.7", "8.9"])
    assert result.exit_code == 0
    assert "CGPA: 8.78" in result.output


@pytest.mark.parametrize("bad_value", ["nan", "inf", "-inf"])
def test_cli_rejects_non_finite_values(bad_value):
    args = (
        ["cgpa", "--sgpa", "--", bad_value]
        if bad_value.startswith("-")
        else [
            "cgpa",
            "--sgpa",
            bad_value,
        ]
    )
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert "between 0 and 10" in result.output


def test_cli_error():
    result = CliRunner().invoke(app, ["cgpa", "--sgpa", "11"])
    assert result.exit_code == 1
    assert "between 0 and 10" in result.output


@pytest.mark.parametrize(
    "args",
    [
        ["cgpa", "--sgpa", "-1"],
        ["cgpa", "--sgpa", "8", "-1"],
        ["cgpa", "--sgpa", "-inf"],
    ],
)
def test_cli_negative_values_show_range_error(args):
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert "between 0 and 10" in result.output


def test_cli_unknown_option_still_errors():
    result = CliRunner().invoke(app, ["cgpa", "--sgap", "8"])
    assert result.exit_code == 2
    assert "No such option: --sgap" in Text.from_ansi(result.output).plain


def test_cli_help_still_works():
    result = CliRunner().invoke(app, ["cgpa", "--help"])
    assert result.exit_code == 0
    assert "--sgpa" in Text.from_ansi(result.output).plain


@pytest.mark.parametrize(
    "args, expected",
    [
        (["cgpa", "--sgpa", "8", "9", "--json"], {"cgpa": "8.50"}),
        (
            ["cgpa", "--sgpa", "8.4", "9.1", "8.7", "8.9", "--json"],
            {"cgpa": "8.78"},
        ),
    ],
)
def test_cli_json(args, expected):
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0
    assert json.loads(result.output) == expected


def test_cli_json_error():
    result = CliRunner().invoke(app, ["cgpa", "--sgpa", "11", "--json"])
    assert result.exit_code == 1
    assert "between 0 and 10" in result.output
