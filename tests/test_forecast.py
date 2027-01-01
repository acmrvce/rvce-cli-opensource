import json

import pytest
from typer.testing import CliRunner

from rvce_cli.commands.forecast import forecast_attendance
from rvce_cli.main import app


def test_unreachable_example_from_issue():
    res = forecast_attendance(32, 42, 20, 85)
    assert res.best_percent == 83.9
    assert res.reachable is False
    assert res.must_attend is None


def test_reachable_and_already_safe():
    res = forecast_attendance(32, 42, 40, 85)
    assert res.reachable is True
    assert res.must_attend == 38

    safe = forecast_attendance(90, 90, 10, 85)
    assert safe.reachable is True
    assert safe.must_attend == 0
    assert safe.best_percent == 100.0


def test_remaining_zero():
    ok = forecast_attendance(17, 20, 0, 85)
    assert ok.reachable is True
    assert ok.must_attend == 0

    no = forecast_attendance(16, 20, 0, 85)
    assert no.reachable is False
    assert no.must_attend is None


@pytest.mark.parametrize(
    "attended, total, remaining, target",
    [(5, 0, 10, 85), (12, 10, 5, 85), (5, 10, -1, 85), (5, 10, 5, 0)],
)
def test_invalid_inputs(attended, total, remaining, target):
    with pytest.raises(ValueError):
        forecast_attendance(attended, total, remaining, target)


def test_cli_outputs():
    unreach = CliRunner().invoke(
        app,
        [
            "forecast",
            "--attended",
            "32",
            "--total",
            "42",
            "--remaining",
            "20",
            "--target",
            "85",
        ],
    )
    assert unreach.exit_code == 0
    assert "83.9%" in unreach.output
    assert "out of reach" in unreach.output

    as_json = CliRunner().invoke(
        app,
        [
            "forecast",
            "--attended",
            "32",
            "--total",
            "42",
            "--remaining",
            "40",
            "--target",
            "85",
            "--json",
        ],
    )
    assert as_json.exit_code == 0
    data = json.loads(as_json.output)
    assert data["reachable"] is True
    assert data["must_attend"] == 38
