from collections import Counter

import pytest
from typer.testing import CliRunner

from rvce_cli.commands.teams import split_teams
from rvce_cli.main import app


@pytest.mark.parametrize(
    "size, expected_sizes", [(1, [1, 1, 1, 1, 1]), (2, [2, 2, 1]), (6, [5])]
)
def test_split_teams_uses_every_name_once(size, expected_sizes):
    names = ["Asha", "Ravi", "Meera", "Kiran", "Asha"]
    original = names.copy()

    teams = split_teams(names, size, seed=42)

    assert [len(team) for team in teams] == expected_sizes
    assert Counter(name for team in teams for name in team) == Counter(original)
    assert names == original


def test_seed_reproduces_teams():
    names = ["Asha", "Ravi", "Meera", "Kiran", "Dev"]
    assert split_teams(names, 2, seed=42) == split_teams(names, 2, seed=42)


@pytest.mark.parametrize("size", [0, -1])
def test_invalid_size_raises(size):
    with pytest.raises(ValueError, match="at least 1"):
        split_teams(["Asha"], size)


def test_empty_names_raises():
    with pytest.raises(ValueError, match="at least one name"):
        split_teams([], 2)


def test_cli_numbered_teams_and_seed():
    names = ["Asha", "Ravi", "Meera", "Kiran", "Dev"]
    args = ["teams", "--size", "2", "--seed", "42", *names]

    result = CliRunner().invoke(app, args)
    repeated = CliRunner().invoke(app, args)

    assert result.exit_code == repeated.exit_code == 0
    assert result.output == repeated.output
    lines = result.output.strip().splitlines()
    assert len(lines) == 3
    members = []
    for number, line in enumerate(lines, start=1):
        prefix = f"Team {number}: "
        assert line.startswith(prefix)
        members.extend(line.removeprefix(prefix).split(", "))
    assert Counter(members) == Counter(names)
    assert len(lines[-1].removeprefix("Team 3: ").split(", ")) == 1


@pytest.mark.parametrize("size", ["0", "-1"])
def test_cli_rejects_invalid_size(size):
    result = CliRunner().invoke(app, ["teams", "--size", size, "Asha"])
    assert result.exit_code != 0
    assert "at least 1" in result.output


def test_cli_rejects_empty_names():
    result = CliRunner().invoke(app, ["teams", "--size", "2"])
    assert result.exit_code != 0


def test_cli_help_explains_leftover_team():
    result = CliRunner().invoke(app, ["teams", "--help"])
    assert result.exit_code == 0
    assert "last team may be smaller" in result.output


def test_cli_without_seed_keeps_names_literal():
    result = CliRunner().invoke(
        app, ["teams", "--size", "2", "[red]Asha[/red]", "Ravi Kumar"]
    )
    assert result.exit_code == 0
    assert "[red]Asha[/red]" in result.output
    assert "Ravi Kumar" in result.output
