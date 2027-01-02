import pytest
from typer.testing import CliRunner

from rvce_cli.commands.pomodoro import build_schedule, run_timer
from rvce_cli.main import app


def test_build_schedule_multiple_rounds():
    assert build_schedule(25, 5, 3) == [
        ("Work 1/3", 25),
        ("Break 1/2", 5),
        ("Work 2/3", 25),
        ("Break 2/2", 5),
        ("Work 3/3", 25),
    ]


def test_build_schedule_single_round():
    assert build_schedule(25, 5, 1) == [("Work 1/1", 25)]


@pytest.mark.parametrize(
    "args",
    [
        ["pomodoro", "--work", "0"],
        ["pomodoro", "--work", "-5"],
        ["pomodoro", "--break", "0"],
        ["pomodoro", "--break", "-1"],
        ["pomodoro", "--rounds", "0"],
        ["pomodoro", "--rounds", "-2"],
    ],
)
def test_cli_rejects_non_positive_options(args):
    result = CliRunner().invoke(app, args)
    assert result.exit_code != 0


def test_run_timer_with_fake_sleep(capsys):
    slept = []

    def fake_sleep(seconds):
        slept.append(seconds)

    schedule = build_schedule(1, 1, 2)
    run_timer(schedule, fake_sleep)

    assert len(slept) == 180
    assert all(s == 1 for s in slept)
    output = capsys.readouterr().out
    assert "Work 1/2" in output
    assert "Break 1/1" in output
    assert "Work 2/2" in output


def test_cli_pomodoro_with_mocked_sleep(monkeypatch):
    slept = []
    monkeypatch.setattr(
        "rvce_cli.commands.pomodoro.time.sleep", lambda s: slept.append(s)
    )

    result = CliRunner().invoke(
        app, ["pomodoro", "--work", "1", "--break", "1", "--rounds", "2"]
    )

    assert result.exit_code == 0
    assert len(slept) == 180
    assert "Pomodoro session complete!" in result.output


def test_cli_pomodoro_ctrl_c(monkeypatch):
    def raise_interrupt(_seconds):
        raise KeyboardInterrupt

    monkeypatch.setattr("rvce_cli.commands.pomodoro.time.sleep", raise_interrupt)

    result = CliRunner().invoke(
        app, ["pomodoro", "--work", "1", "--break", "1", "--rounds", "2"]
    )

    assert result.exit_code == 0
    assert "stopped" in result.output.lower()
    assert "Traceback" not in result.output
