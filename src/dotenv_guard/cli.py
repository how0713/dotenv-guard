"""Command-line interface for dotenv-guard."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from dotenv_guard import __version__
from dotenv_guard.checker import run_check
from dotenv_guard.reporter import render_json, render_rich

app = typer.Typer(
    name="dotenv-guard",
    help="Validate .env files against .env.example and catch accidentally committed secrets.",
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"dotenv-guard {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            "-V",
            callback=_version_callback,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = None,
) -> None:
    """dotenv-guard CLI entry point."""


@app.command()
def check(
    env: Annotated[
        Path,
        typer.Option("--env", "-e", help="Path to the .env file to validate."),
    ] = Path(".env"),
    example: Annotated[
        Path,
        typer.Option("--example", "-x", help="Path to the reference .env.example file."),
    ] = Path(".env.example"),
    strict: Annotated[
        bool,
        typer.Option(
            "--strict",
            help="Treat undocumented extra keys in .env as errors instead of warnings.",
        ),
    ] = False,
    example_only: Annotated[
        bool,
        typer.Option(
            "--example-only",
            help="Only audit .env.example for suspected secrets without requiring .env.",
        ),
    ] = False,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Output report in JSON format."),
    ] = False,
) -> None:
    """Validate .env parity, inline types, and scan .env.example for secrets."""
    console = Console()

    if not example.exists():
        console.print(f"[bold red]ERROR[/bold red] Example file not found: {example}")
        raise typer.Exit(code=2)

    if not example_only and not env.exists():
        console.print(f"[bold red]ERROR[/bold red] Env file not found: {env}")
        raise typer.Exit(code=2)

    result = run_check(
        example_path=example,
        env_path=None if example_only else env,
        strict=strict,
        example_only=example_only,
    )

    if as_json:
        typer.echo(render_json(result))
    else:
        render_rich(result, console)

    if result.has_errors:
        raise typer.Exit(code=1)
