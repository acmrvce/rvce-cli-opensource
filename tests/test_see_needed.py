import json

import pytest
from typer.testing import CliRunner

from rvce_cli.commands.see_needed import calculate_see_needed
from rvce_cli.main import app


@pytest.mark.parametrize(
    "cie, target, min_see, expected",
    [
        (42, 80, None, 76),
        (42, 95, None, 106),  # impossible
        (45, 40, None, -10),  # already reached
        (45, 40, 35, 35),  # min_see floor applied
        (40, 60.2, None, 41),  # rounds up to whole SEE mark
    ],
)
def test_calculate_see_needed(cie, target, min_see, expected):
    assert calculate_see_needed(cie, target, min_see=min_see) == expected


@pytest.mark.parametrize(
    "cie, target, min_see",
    [(-1, 80, None), (51, 80, None), (40, -1, None), (40, 101, None), (40, 80, 101)],
)
def test_invalid_inputs(cie, target, min_see):
    with pytest.raises(ValueError):
        calculate_see_needed(cie, target, min_see=min_see)


def test_cli_outputs():
    ok = CliRunner().invoke(app, ["see-needed", "--cie", "42", "--target", "80"])
    assert ok.exit_code == 0
    assert "76/100" in ok.output

    impossible = CliRunner().invoke(
        app, ["see-needed", "--cie", "42", "--target", "95"]
    )
    assert impossible.exit_code == 0
    assert "not reachable" in impossible.output
    assert "106/100" in impossible.output

    reached = CliRunner().invoke(app, ["see-needed", "--cie", "45", "--target", "40"])
    assert reached.exit_code == 0
    assert "already reached" in reached.output

    floor = CliRunner().invoke(
        app,
        ["see-needed", "--cie", "45", "--target", "40", "--min-see", "35", "--json"],
    )
    assert floor.exit_code == 0
    assert json.loads(floor.output)["see_needed"] == 35
