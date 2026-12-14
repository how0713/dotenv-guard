"""Output formatters for dotenv-guard check results."""

from __future__ import annotations

import json

from rich.console import Console
from rich.table import Table

from dotenv_guard.checker import CheckResult


def render_json(result: CheckResult) -> str:
    """Serialize CheckResult to a machine-readable JSON string."""
    payload = {
        "ok": not result.has_errors,
        "checked_keys": result.checked_keys,
        "errors": result.error_count,
        "warnings": result.warning_count,
        "example_path": str(result.example_path),
        "env_path": str(result.env_path) if result.env_path else None,
        "issues": [
            {
                "severity": issue.severity,
                "code": issue.code,
                "key": issue.key,
                "message": issue.message,
                "source": issue.source,
            }
            for issue in result.issues
        ],
    }
    return json.dumps(payload, indent=2)


def render_rich(result: CheckResult, console: Console) -> None:
    """Render CheckResult as a Rich terminal table or success message."""
    if not result.issues:
        console.print(
            f"[bold green]PASS[/bold green] Checked {result.checked_keys} key(s) with 0 issues."
        )
        return

    table = Table(title="dotenv-guard report", show_lines=False)
    table.add_column("Severity", style="bold", no_wrap=True)
    table.add_column("Code", no_wrap=True)
    table.add_column("Key", style="cyan", no_wrap=True)
    table.add_column("Message")

    for issue in result.issues:
        sev_label = "[red]ERROR[/red]" if issue.severity == "error" else "[yellow]WARN[/yellow]"
        table.add_row(sev_label, issue.code, issue.key, issue.message)

    console.print(table)
    status = "[bold red]FAIL[/bold red]" if result.has_errors else "[bold yellow]PASS[/bold yellow]"
    console.print(
        f"{status} Checked {result.checked_keys} key(s): "
        f"{result.error_count} error(s), {result.warning_count} warning(s)."
    )
