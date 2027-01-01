import json

import pytest
from rich.text import Text
from typer.testing import CliRunner

from rvce_cli.commands.attendance import classes_needed
from rvce_cli.main import app


@pytest.mark.parametrize(
    "attended, total, target, expected",
    [
        (32, 42, 85, 25),
        (17, 20, 85, 0),  # exactly on target
        (40, 42, 85, 0),  # above target
        (0, 1, 50, 1),
        (10, 10, 100, 0),
    ],
)
def test_classes_needed(attended, total, target, expected):
    assert classes_needed(attended, total, target) == expected


@pytest.mark.parametrize(
    "attended, total, target",
    [(0, 0, 85), (-1, 10, 85), (11, 10, 85), (5, 10, 0), (5, 10, 101), (9, 10, 100)],
)
def test_invalid_input_raises(attended, total, target):
    with pytest.raises(ValueError):
        classes_needed(attended, total, target)


def test_cli():
    result = CliRunner().invoke(
        app, ["attendance", "--attended", "32", "--total", "42"]
    )
    assert result.exit_code == 0
    assert "next 25 classes" in result.output


def test_cli_error():
    result = CliRunner().invoke(app, ["attendance", "--attended", "5", "--total", "0"])
    assert result.exit_code == 1
    assert "greater than 0" in result.output


def test_cli_hundred_percent_no_longer_possible():
    result = CliRunner().invoke(
        app,
        ["attendance", "--attended", "9", "--total", "10", "--target", "100"],
    )
    assert result.exit_code == 1
    assert "no longer possible" in result.output


def test_cli_singular_class():
    result = CliRunner().invoke(
        app, ["attendance", "--attended", "16", "--total", "19"]
    )
    assert result.exit_code == 0
    assert "next 1 class" in result.output
    assert "next 1 classes" not in result.output


def test_cli_at_or_above():
    result = CliRunner().invoke(
        app, ["attendance", "--attended", "17", "--total", "20"]
    )
    assert result.exit_code == 0
    assert "at or above" in result.output


def test_cli_just_above_target_rounds_margin_to_zero():
    result = CliRunner().invoke(
        app, ["attendance", "--attended", "8501", "--total", "10000"]
    )
    assert result.exit_code == 0
    assert "at or above" in result.output
    assert "0.0%" not in result.output


def test_cli_shows_margin_above_target():
    result = CliRunner().invoke(
        app, ["attendance", "--attended", "40", "--total", "42"]
    )
    assert result.exit_code == 0
    assert "10.2% above 85%" in result.output


def test_help_shows_example():
    result = CliRunner().invoke(app, ["attendance", "--help"])
    assert result.exit_code == 0
    # CI forces coloured output, which can split option names with colour codes.
    output = Text.from_ansi(result.output).plain
    # Check word by word, because help text wraps in narrow terminals.
    for word in ("Example:", "--attended", "32", "--total", "42", "--target", "85"):
        assert word in output


def test_range_default():
    runner = CliRunner()
    result = runner.invoke(app, ["attendance", "--help"])
    assert result.exit_code == 0
    plain = Text.from_ansi(result.output).plain
    cleaned = " ".join(plain.replace("│", " ").split())
    assert (
        "Attendance percentage you want. Range: 1-100 (inclusive). Default: 85."
        in cleaned
    )


def test_cli_json():
    result = CliRunner().invoke(
        app,
        [
            "attendance",
            "--attended",
            "32",
            "--total",
            "42",
            "--target",
            "85",
            "--json",
        ],
    )
    assert result.exit_code == 0
    assert json.loads(result.output) == {
        "attended": 32,
        "total": 42,
        "target": 85,
        "current_percent": 76.2,
        "classes_needed": 25,
    }


def test_cli_json_default_target():
    result = CliRunner().invoke(
        app, ["attendance", "--attended", "17", "--total", "20", "--json"]
    )
    assert result.exit_code == 0
    assert json.loads(result.output) == {
        "attended": 17,
        "total": 20,
        "target": 85,
        "current_percent": 85.0,
        "classes_needed": 0,
    }


def test_cli_json_error():
    result = CliRunner().invoke(
        app, ["attendance", "--attended", "5", "--total", "0", "--json"]
    )
    assert result.exit_code == 1
    assert "greater than 0" in result.output


@pytest.mark.parametrize(
    "args, expected",
    [
        (
            ["--attended", "50", "--total", "42"],
            "Attended classes must be between 0 and the total",
        ),
        (
            ["--attended", "5", "--total", "10", "--target", "0"],
            "Target must be between 1 and 100",
        ),
        (
            ["--attended", "5", "--total", "10", "--target", "101"],
            "Target must be between 1 and 100",
        ),
    ],
)
def test_cli_invalid_inputs(args, expected):
    result = CliRunner().invoke(app, ["attendance", *args])
    assert result.exit_code == 1
    assert expected in result.output


@pytest.mark.parametrize(
    "attended,total,target,expected",
    [
        (8499, 10000, 85, 84.9),
        (32, 42, 85, 76.2),
        (17, 20, 85, 85.0),
        (74999, 100000, 75, 74.9),
    ],
)
def test_current_percent_near_target(attended, total, target, expected):
    args = [
        "attendance",
        "--attended",
        str(attended),
        "--total",
        str(total),
        "--target",
        str(target),
    ]
    runner = CliRunner()
    human = runner.invoke(app, args)
    data = runner.invoke(app, [*args, "--json"])
    assert human.exit_code == data.exit_code == 0
    assert f"Current: {expected}%" in Text.from_ansi(human.output).plain
    assert json.loads(data.output)["current_percent"] == expected
