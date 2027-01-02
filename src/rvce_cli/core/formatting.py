"""Shared helpers for terminal output."""

from typing import NoReturn

import typer
from rich.console import Console
from rich.markup import escape


def fail(message: str) -> NoReturn:
    """Print an error message and exit with status code 1."""
    Console(stderr=True).print(f"[red]Error:[/red] {escape(message)}")
    raise typer.Exit(code=1)
