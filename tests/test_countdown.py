import json
from datetime import date
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from rvce_cli.commands.countdown import days_until
from rvce_cli.main import app


@pytest.mark.parametrize(
    "target, today, expected",
    [
        ("2027-05-10", date(2027, 5, 1), 9),
        ("2027-05-02", date(2027, 5, 1), 1),
        ("2027-05-01", date(2027, 5, 1), 0),
        ("2027-04-30", date(2027, 5, 1), -1),
        ("2027-04-21", date(2027, 5, 1), -10),
    ],
)
def test_days_until(target, today, expected):
    assert days_until(target, today=today) == expected


@pytest.mark.parametrize("bad", ["not-a-date", "2027-13-01", "10-05-2027"])
def test_days_until_invalid_date(bad):
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        days_until(bad, today=date(2027, 5, 1))


def test_cli_future_with_label():
    with patch("rvce_cli.commands.countdown.date") as mock_date:
        mock_date.fromisoformat.side_effect = date.fromisoformat
        mock_date.today.return_value = date(2027, 5, 1)
        result = CliRunner().invoke(
            app, ["countdown", "2027-05-10", "--label", "Sem exams"]
        )
    assert result.exit_code == 0
    assert "Sem exams: 9 days remaining" in result.output


def test_cli_past_and_today():
    with patch("rvce_cli.commands.countdown.date") as mock_date:
        mock_date.fromisoformat.side_effect = date.fromisoformat
        mock_date.today.return_value = date(2027, 5, 10)
        today_res = CliRunner().invoke(app, ["countdown", "2027-05-10"])
        past_res = CliRunner().invoke(app, ["countdown", "2027-05-07"])
    assert today_res.exit_code == 0
    assert "Today" in today_res.output
    assert past_res.exit_code == 0
    assert "3 days ago" in past_res.output


def test_cli_json_and_invalid():
    with patch("rvce_cli.commands.countdown.date") as mock_date:
        mock_date.fromisoformat.side_effect = date.fromisoformat
        mock_date.today.return_value = date(2027, 5, 1)
        ok = CliRunner().invoke(
            app, ["countdown", "2027-05-02", "--label", "Quiz", "--json"]
        )
    assert ok.exit_code == 0
    assert json.loads(ok.output) == {"date": "2027-05-02", "label": "Quiz", "days": 1}

    bad = CliRunner().invoke(app, ["countdown", "bad-date"])
    assert bad.exit_code == 1
    assert "YYYY-MM-DD" in bad.output
