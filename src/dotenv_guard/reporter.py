"""Output formatters for dotenv-guard check results."""

from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console
from rich.table import Table

from dotenv_guard import __version__
from dotenv_guard.checker import CheckResult

_SARIF_SCHEMA = "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/sarif-2.1/schema/sarif-schema-2.1.0.json"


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


def render_sarif(result: CheckResult) -> str:
    """Serialize CheckResult to SARIF 2.1.0 JSON for GitHub Code Scanning."""
    rules_seen: dict[str, dict[str, object]] = {}
    sarif_results: list[dict[str, object]] = []

    for issue in result.issues:
        if issue.code not in rules_seen:
            rules_seen[issue.code] = {
                "id": issue.code,
                "name": issue.code,
                "shortDescription": {"text": f"envfence rule {issue.code}"},
            }

        artifact_uri = Path(issue.source).as_posix()
        sarif_results.append(
            {
                "ruleId": issue.code,
                "level": "error" if issue.severity == "error" else "warning",
                "message": {"text": f"[{issue.key}] {issue.message}"},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": artifact_uri},
                        }
                    }
                ],
            }
        )

    payload = {
        "$schema": _SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "envfence",
                        "version": __version__,
                        "informationUri": "https://github.com/how0713/dotenv-guard",
                        "rules": list(rules_seen.values()),
                    }
                },
                "results": sarif_results,
            }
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
