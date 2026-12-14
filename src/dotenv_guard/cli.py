"""Command-line interface for dotenv-guard / envfence."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from dotenv_guard import __version__
from dotenv_guard.checker import run_check
from dotenv_guard.reporter import render_json, render_rich
from dotenv_guard.scanner import merge_example_file, render_example_content, scan_python_files

app = typer.Typer(
    name="envfence",
    help="Validate .env files against .env.example and catch accidentally committed secrets.",
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"envfence {__version__}")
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
    """envfence CLI entry point."""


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


@app.command()
def init(
    path: Annotated[
        Path,
        typer.Option("--path", "-p", help="Project directory or Python file to scan."),
    ] = Path("."),
    output: Annotated[
        Path,
        typer.Option("--output", "-o", help="Output path for the generated .env.example file."),
    ] = Path(".env.example"),
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview discovered variables without writing any file."),
    ] = False,
    merge: Annotated[
        bool,
        typer.Option(
            "--merge",
            help="Append only newly discovered keys to an existing .env.example file.",
        ),
    ] = False,
    force: Annotated[
        bool,
        typer.Option("--force", help="Overwrite an existing .env.example file."),
    ] = False,
) -> None:
    """Scan Python source files for env var references and generate .env.example."""
    console = Console()

    if not path.exists():
        console.print(f"[bold red]ERROR[/bold red] Scan path not found: {path}")
        raise typer.Exit(code=2)

    if merge and force:
        console.print("[bold red]ERROR[/bold red] Choose either --merge or --force, not both.")
        raise typer.Exit(code=2)

    discovered = scan_python_files(path)
    if not discovered:
        console.print("[yellow]No environment variable references found.[/yellow]")
        return

    table = Table(title=f"Discovered {len(discovered)} environment variable(s)")
    table.add_column("Key", style="cyan", no_wrap=True)
    table.add_column("Required", no_wrap=True)
    table.add_column("Default", no_wrap=True)
    table.add_column("Locations")

    for item in discovered:
        req = "No (optional)" if item.optional else "Yes"
        default_display = item.default_value if item.default_value is not None else "-"
        locs = ", ".join(item.locations[:3])
        if len(item.locations) > 3:
            locs += f" (+{len(item.locations) - 3} more)"
        table.add_row(item.key, req, default_display, locs)

    console.print(table)

    if dry_run:
        console.print("[dim]Dry run: no files were written.[/dim]")
        return

    if output.exists():
        if merge:
            merged_text, added = merge_example_file(output, discovered)
            if not added:
                console.print(f"[green]Up to date[/green] No new keys to add to {output}.")
                return
            output.write_text(merged_text, encoding="utf-8")
            console.print(
                f"[bold green]UPDATED[/bold green] Added {len(added)} new key(s) to {output}."
            )
            return

        if not force:
            console.print(
                f"[bold red]ERROR[/bold red] {output} already exists. "
                "Use --merge to append new keys or --force to overwrite."
            )
            raise typer.Exit(code=1)

    output.write_text(render_example_content(discovered), encoding="utf-8")
    console.print(f"[bold green]CREATED[/bold green] Wrote {len(discovered)} key(s) to {output}.")
