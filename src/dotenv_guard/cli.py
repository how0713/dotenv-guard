"""Command-line interface for dotenv-guard / envfence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from dotenv_guard import __version__
from dotenv_guard.checker import run_check
from dotenv_guard.config import load_config
from dotenv_guard.differ import diff_env_files
from dotenv_guard.doctor import run_doctor
from dotenv_guard.reporter import render_json, render_rich, render_sarif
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
        Path | None,
        typer.Option("--env", "-e", help="Path to the .env file to validate."),
    ] = None,
    example: Annotated[
        Path | None,
        typer.Option("--example", "-x", help="Path to the reference .env.example file."),
    ] = None,
    strict: Annotated[
        bool | None,
        typer.Option(
            "--strict/--no-strict",
            help="Treat undocumented extra keys in .env as errors instead of warnings.",
        ),
    ] = None,
    example_only: Annotated[
        bool,
        typer.Option(
            "--example-only",
            help="Only audit .env.example for suspected secrets without requiring .env.",
        ),
    ] = False,
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            "-c",
            help="Path to pyproject.toml containing [tool.envfence] settings.",
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Output report in JSON format."),
    ] = False,
    as_sarif: Annotated[
        bool,
        typer.Option("--sarif", help="Output report in SARIF 2.1.0 format for Code Scanning."),
    ] = False,
) -> None:
    """Validate .env parity, inline types, and scan .env.example for secrets."""
    console = Console()
    if as_json and as_sarif:
        console.print("[bold red]ERROR[/bold red] Choose either --json or --sarif, not both.")
        raise typer.Exit(code=2)

    cfg = load_config(config)

    resolved_env = env if env is not None else (cfg.env or Path(".env"))
    resolved_example = example if example is not None else (cfg.example or Path(".env.example"))
    resolved_strict = strict if strict is not None else bool(cfg.strict)

    if not resolved_example.exists():
        console.print(f"[bold red]ERROR[/bold red] Example file not found: {resolved_example}")
        raise typer.Exit(code=2)

    if not example_only and not resolved_env.exists():
        console.print(f"[bold red]ERROR[/bold red] Env file not found: {resolved_env}")
        raise typer.Exit(code=2)

    result = run_check(
        example_path=resolved_example,
        env_path=None if example_only else resolved_env,
        strict=resolved_strict,
        example_only=example_only,
        ignore_keys=cfg.ignore_keys,
    )

    if as_json:
        typer.echo(render_json(result))
    elif as_sarif:
        typer.echo(render_sarif(result))
    else:
        render_rich(result, console)

    if result.has_errors:
        raise typer.Exit(code=1)


@app.command()
def diff(
    left: Annotated[
        Path,
        typer.Argument(help="Left .env file to compare."),
    ],
    right: Annotated[
        Path,
        typer.Argument(help="Right .env file to compare."),
    ],
    show_same: Annotated[
        bool,
        typer.Option("--show-same", help="Include keys whose values match in both files."),
    ] = False,
    fail_on_diff: Annotated[
        bool,
        typer.Option("--fail-on-diff", help="Exit with code 1 if any differences are found."),
    ] = False,
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            "-c",
            help="Path to pyproject.toml containing [tool.envfence] settings.",
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Output diff in JSON format."),
    ] = False,
) -> None:
    """Compare two .env files by key status without ever printing secret values."""
    console = Console()

    for target in (left, right):
        if not target.exists():
            console.print(f"[bold red]ERROR[/bold red] File not found: {target}")
            raise typer.Exit(code=2)

    cfg = load_config(config)
    result = diff_env_files(left, right, ignore_keys=cfg.ignore_keys)
    visible = [e for e in result.entries if show_same or e.status != "same"]

    if as_json:
        payload = {
            "left": str(result.left_path),
            "right": str(result.right_path),
            "has_differences": result.has_differences,
            "diff_count": result.diff_count,
            "entries": [{"key": e.key, "status": e.status} for e in visible],
        }
        typer.echo(json.dumps(payload, indent=2))
    elif not visible:
        console.print(
            f"[bold green]IDENTICAL[/bold green] No key differences between {left} and {right}."
        )
    else:
        table = Table(title=f"envfence diff: {left} vs {right}")
        table.add_column("Key", style="cyan", no_wrap=True)
        table.add_column("Status", no_wrap=True)
        status_labels = {
            "only_left": f"[yellow]ONLY IN {left.name}[/yellow]",
            "only_right": f"[blue]ONLY IN {right.name}[/blue]",
            "changed": "[magenta]VALUE DIFFERS (masked)[/magenta]",
            "same": "[green]SAME[/green]",
        }
        for entry in visible:
            table.add_row(entry.key, status_labels[entry.status])
        console.print(table)

    if fail_on_diff and result.has_differences:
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


@app.command()
def doctor(
    path: Annotated[
        Path,
        typer.Option("--path", "-p", help="Project root directory to inspect."),
    ] = Path("."),
    env: Annotated[
        Path | None,
        typer.Option("--env", "-e", help="Path to the .env file (default: <path>/.env)."),
    ] = None,
    example: Annotated[
        Path | None,
        typer.Option(
            "--example", "-x", help="Path to the .env.example file (default: <path>/.env.example)."
        ),
    ] = None,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Output diagnostics in JSON format."),
    ] = False,
) -> None:
    """Run repository hygiene checks (.gitignore, Git tracking, and duplicate keys)."""
    console = Console()
    if not path.exists() or not path.is_dir():
        console.print(f"[bold red]ERROR[/bold red] Directory not found: {path}")
        raise typer.Exit(code=2)

    resolved_env = env if env is not None else path / ".env"
    resolved_example = example if example is not None else path / ".env.example"

    result = run_doctor(path, resolved_env, resolved_example)

    if as_json:
        payload = {
            "ok": not result.has_errors,
            "root": str(result.root),
            "errors": result.error_count,
            "warnings": result.warning_count,
            "findings": [
                {"severity": f.severity, "check": f.check, "message": f.message}
                for f in result.findings
            ],
        }
        typer.echo(json.dumps(payload, indent=2))
    else:
        table = Table(title="envfence doctor")
        table.add_column("Status", style="bold", no_wrap=True)
        table.add_column("Check", style="cyan", no_wrap=True)
        table.add_column("Message")
        labels = {
            "ok": "[green]PASS[/green]",
            "warning": "[yellow]WARN[/yellow]",
            "error": "[red]FAIL[/red]",
        }
        for finding in result.findings:
            table.add_row(labels[finding.severity], finding.check, finding.message)
        console.print(table)

    if result.has_errors:
        raise typer.Exit(code=1)
