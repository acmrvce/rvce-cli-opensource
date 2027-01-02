import subprocess
import sys

import pytest
import typer
from rich.text import Text

from rvce_cli.core.formatting import fail


def tests_fail_print_message_and_exits(capsys):
    with pytest.raises(typer.Exit) as exc_info:
        fail("something went wrong")

    assert exc_info.value.exit_code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Error: something went wrong" in Text.from_ansi(captured.err).plain


def test_fail_prints_square_brackets_literally(capsys):
    with pytest.raises(typer.Exit):
        fail("bad value [red]")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "bad value [red]" in Text.from_ansi(captured.err).plain


@pytest.mark.parametrize("args", [["cgpa", "11"], ["cgpa", "11", "--json"]])
def test_cli_errors_write_only_to_stderr(args):
    proc = subprocess.run(
        [sys.executable, "-c", "from rvce_cli.main import app; app()", *args],
        capture_output=True,
        text=True,
    )

    assert proc.returncode == 1
    assert proc.stdout == ""
    assert (
        "Error: Each SGPA must be between 0 and 10" in Text.from_ansi(proc.stderr).plain
    )
