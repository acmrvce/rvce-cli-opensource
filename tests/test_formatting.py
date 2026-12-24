import pytest
import typer

from rvce_cli.core.formatting import fail

def test_fail_print_message_and_exits(capsys):
    with pytest.raises(typer.Exit) as exc_info:
        fail("something went wrong")

    assert exc_info.value.exit_code == 1
    captured = capsys.readouterr()
    assert "Error: something went wrong" in captured.out    


def test_fail_prints_square_brackets_literally(capsys):
    with pytest.raises(typer.Exit):
        fail("bad value [red]")

    captured = capsys.readouterr()
    assert "bad value [red]" in captured.out        