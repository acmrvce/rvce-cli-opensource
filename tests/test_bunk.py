import json

import pytest
from typer.testing import CliRunner

from rvce_cli.commands.bunk import classes_can_miss
from rvce_cli.main import app


@pytest.mark.parametrize(
    "attended, total, target, expected",
    [
        (40, 42, 85, 5),
        (18, 20, 85, 1),
        (17, 20, 85, 0),  # exactly on target
        (3, 4, 50, 2),  # lands exactly on target after missing 2
        (32, 42, 85, 0),  # below target
        (0, 10, 85, 0),  # nothing attended
        (10, 10, 100, 0),
        (9, 10, 100, 0),  # 100% already lost
    ],
)
def test_classes_can_miss(attended, total, target, expected):
    assert classes_can_miss(attended, total, target) == expected


def test_formula_matches_simple_loop():
    for total in range(1, 31):
        for attended in range(total + 1):
            for target in range(1, 101):
                # Skip one class at a time while the next skip is still safe.
                # Whole-number comparison, so there is no rounding here either.
                missed = 0
                while attended * 100 >= target * (total + missed + 1):
                    missed += 1
                assert classes_can_miss(attended, total, target) == missed, (
                    f"attended={attended}, total={total}, target={target}"
                )


@pytest.mark.parametrize(
    "attended, total, target, message",
    [
        (0, 0, 85, "greater than 0"),
        (-1, 10, 85, "between 0 and the total"),
        (11, 10, 85, "between 0 and the total"),
        (5, 10, 0, "between 1 and 100"),
        (5, 10, 101, "between 1 and 100"),
    ],
)
def test_invalid_input_raises(attended, total, target, message):
    with pytest.raises(ValueError, match=message):
        classes_can_miss(attended, total, target)


def test_cli_uses_default_target():
    result = CliRunner().invoke(app, ["bunk", "--attended", "40", "--total", "42"])
    assert result.exit_code == 0
    assert "miss 5 classes in a row" in result.output
    assert "at or above 85%" in result.output


def test_cli_singular_class():
    result = CliRunner().invoke(app, ["bunk", "--attended", "18", "--total", "20"])
    assert result.exit_code == 0
    assert "miss 1 class in a row" in result.output


def test_cli_exactly_on_target():
    result = CliRunner().invoke(app, ["bunk", "--attended", "17", "--total", "20"])
    assert result.exit_code == 0
    assert "miss 0 classes in a row" in result.output
    assert "below" not in result.output


def test_cli_below_target():
    result = CliRunner().invoke(app, ["bunk", "--attended", "32", "--total", "42"])
    assert result.exit_code == 0
    assert "miss 0 classes" in result.output
    assert "below 85%" in result.output


def test_cli_json():
    result = CliRunner().invoke(
        app,
        ["bunk", "--attended", "40", "--total", "42", "--target", "75", "--json"],
    )
    assert result.exit_code == 0
    assert json.loads(result.output) == {
        "attended": 40,
        "total": 42,
        "target": 75,
        "classes_can_miss": 11,
    }


def test_cli_error():
    result = CliRunner().invoke(app, ["bunk", "--attended", "5", "--total", "0"])
    assert result.exit_code == 1
    assert "greater than 0" in result.output
