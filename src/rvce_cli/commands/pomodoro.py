"""Run a Pomodoro focus timer in the terminal."""

import time
from collections.abc import Callable

import typer
from rich import print
from rich.progress import BarColumn, Progress, TextColumn

app = typer.Typer()


def build_schedule(
    work: int = 25, break_minutes: int = 5, rounds: int = 4
) -> list[tuple[str, int]]:
    """Return the Pomodoro session as a list of (label, minutes)."""
    if work < 1 or break_minutes < 1 or rounds < 1:
        raise ValueError("Work, break, and rounds must each be at least 1")

    schedule: list[tuple[str, int]] = []
    for round_num in range(1, rounds + 1):
        schedule.append((f"Work {round_num}/{rounds}", work))
        if round_num < rounds:
            schedule.append((f"Break {round_num}/{rounds - 1}", break_minutes))
    return schedule


def _format_mm_ss(total_seconds: int) -> str:
    minutes, seconds = divmod(total_seconds, 60)
    return f"{minutes:02d}:{seconds:02d}"


def run_timer(
    schedule: list[tuple[str, int]],
    sleep_fn: Callable[[float], None] = time.sleep,
) -> None:
    """Announce each phase in `schedule` and show a live mm:ss countdown."""
    for label, minutes in schedule:
        color = "green" if label.startswith("Work") else "cyan"
        print(f"Starting [bold {color}]{label}[/bold {color}] ({minutes} min)")
        total_seconds = minutes * 60
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.fields[remaining]} left"),
        ) as progress:
            task_id = progress.add_task(
                label,
                total=total_seconds,
                remaining=_format_mm_ss(total_seconds),
            )
            for elapsed in range(1, total_seconds + 1):
                sleep_fn(1)
                progress.update(
                    task_id,
                    advance=1,
                    remaining=_format_mm_ss(total_seconds - elapsed),
                )


@app.command()
def pomodoro(
    work: int = typer.Option(25, "--work", min=1, help="Work duration in minutes."),
    break_minutes: int = typer.Option(
        5, "--break", min=1, help="Break duration in minutes."
    ),
    rounds: int = typer.Option(4, "--rounds", min=1, help="Number of work rounds."),
) -> None:
    """Run a Pomodoro timer. Example: rvce pomodoro --work 25 --break 5 --rounds 4"""
    schedule = build_schedule(work, break_minutes, rounds)
    try:
        run_timer(schedule, time.sleep)
    except KeyboardInterrupt:
        print("\n[yellow]Pomodoro stopped.[/yellow]")
        raise typer.Exit()
    print("[bold green]Pomodoro session complete![/bold green]")
