# envfence (dotenv-guard)

[![CI](https://github.com/how0713/dotenv-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/how0713/dotenv-guard/actions/workflows/ci.yml)
[![Security](https://github.com/how0713/dotenv-guard/actions/workflows/security.yml/badge.svg)](https://github.com/how0713/dotenv-guard/actions/workflows/security.yml)
[![PyPI version](https://img.shields.io/pypi/v/envfence.svg)](https://pypi.org/project/envfence/)
[![PyPI downloads](https://img.shields.io/pypi/dm/envfence.svg)](https://pypi.org/project/envfence/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

A lightweight Python CLI and pre-commit hook that validates `.env` files against `.env.example`, enforces inline type annotations, and catches accidentally committed secrets before they reach production.

## Why dotenv-guard?

- **Parity checks**: Catch missing keys, empty required values, and undocumented extra keys between `.env` and `.env.example`.
- **Inline type, enum & regex rules**: Annotate expected types and formats directly in `.env.example` comments (`# type: int`, `# type: bool`, `# type: url`, `# type: port`, `# type: email`, `# enum: dev,staging,prod`, `# regex: ^v[0-9]+`, `# optional`).
- **Secret leak & placeholder protection**: Scan `.env.example` for real API keys, tokens, or high-entropy secrets, and warn (or fail under `--strict`) when `.env` still uses unreplaced placeholders or example defaults—never printing raw secret values to logs.
- **AST-based `init` command**: Scan Python source files for `os.getenv`, `os.environ`, and `pydantic-settings` (`BaseSettings`) fields to generate or `--merge` `.env.example` automatically.
- **Safe `diff` & `pyproject.toml` config**: Compare `.env` files without revealing secret values, and configure defaults or `ignore_keys` under `[tool.envfence]`.
- **Repository hygiene (`doctor`)**: Check whether `.gitignore` covers `.env`, catch `.env` files tracked by Git, and detect duplicate keys with `envfence doctor`.
- **CI, SARIF & pre-commit ready**: Clean terminal tables via `rich`, `--json` and `--sarif` (SARIF 2.1.0 for GitHub Code Scanning) output, and non-zero exit codes on errors.

## Commands at a Glance

| Command | Purpose |
| :--- | :--- |
| `envfence check` | Validate `.env` parity, inline `# type:` / `# enum:` / `# regex:` rules, placeholder values, and scan `.env.example` for leaked secrets (`--json`, `--sarif`, `--strict`, `--example-only`) |
| `envfence init` | Statically scan Python `os.getenv`, `os.environ`, and `pydantic-settings` (`BaseSettings`) fields to generate or `--merge` `.env.example` |
| `envfence diff <left> <right>` | Compare two `.env` files by key status while masking all secret values |
| `envfence doctor` | Audit `.gitignore` coverage, detect Git-tracked `.env` files, and catch duplicate keys |

### Sample Terminal Output

```text
                                 envfence report
┏━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Severity ┃ Code              ┃ Key            ┃ Message                                ┃
┡━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ ERROR    │ SECRET_IN_EXAMPLE │ OPENAI_API_KEY │ Suspected secret on line 8 (OpenAI API │
│          │                   │                │ key pattern). Replace with a dummy...  │
│ ERROR    │ INVALID_ENUM      │ APP_ENV        │ Value must be one of: dev, staging,    │
│          │                   │                │ prod.                                  │
│ WARN     │ EXTRA_KEY         │ DEBUG_LOCAL    │ Key exists in env file but is not      │
│          │                   │                │ documented in example file.            │
└──────────┴───────────────────┴────────────────┴────────────────────────────────────────┘
FAIL Checked 5 key(s): 2 error(s), 1 warning(s).
```

## Installation

```bash
pip install envfence
```

Or run directly with `uv`:

```bash
uvx envfence check
```

## Quick Start

Given a `.env.example` file with optional inline annotations:

```dotenv
# type: url
DATABASE_URL=postgres://user:pass@localhost:5432/app

# type: int
PORT=8000

# type: bool
DEBUG=false

# optional
SENTRY_DSN=
```

Run `envfence check` in your project root:

```bash
envfence check
```

### Common Options

```bash
# Custom file paths
envfence check --env .env.local --example .env.example

# Treat undocumented extra keys in .env as errors
envfence check --strict

# Only audit .env.example for leaked secrets (ideal for CI where .env is gitignored)
envfence check --example-only

# Output JSON or SARIF 2.1.0 for CI / GitHub Code Scanning
envfence check --json
envfence check --sarif > envfence.sarif
```

### Generate or Update `.env.example` from Python Code

```bash
# Preview all os.getenv / os.environ references in your project
envfence init --dry-run

# Create a new .env.example file
envfence init

# Append only newly discovered keys without touching existing comments
envfence init --merge
```

### Safely Compare Two `.env` Files

```bash
# Shows only key differences; never prints raw values
envfence diff .env .env.staging

# Fail CI if any differences exist
envfence diff .env .env.example --fail-on-diff --json
```

### Run Repository Hygiene Checks (`doctor`)

```bash
# Check .gitignore coverage, Git-tracked .env files, and duplicate keys
envfence doctor

# Machine-readable JSON output for CI
envfence doctor --json
```

### Configuration (`pyproject.toml`)

```toml
[tool.envfence]
env = ".env"
example = ".env.example"
strict = true
ignore_keys = ["LOCAL_ONLY_FLAG"]
```

## Pre-commit Integration

Add this to your `.pre-commit-config.yaml` to prevent real secrets from being committed into `.env.example`:

```yaml
repos:
  - repo: https://github.com/how0713/dotenv-guard
    rev: v0.6.1
    hooks:
      - id: dotenv-guard
```

## GitHub Action Integration

Run `envfence` automatically in any repository's CI workflow:

```yaml
- name: Audit .env.example for leaked secrets
  uses: how0713/dotenv-guard@v0.6.1
  with:
    example: .env.example
    example-only: "true"
    run-doctor: "true"
    sarif-file: envfence.sarif
```

## Examples

Ready-to-copy templates are included in [`examples/`](examples/):

- [FastAPI + `pydantic-settings`](examples/fastapi-pydantic/) — static `BaseSettings` scanning (`envfence init`) + inline `# type:` / `# enum:` rules.
- [GitHub Code Scanning (SARIF 2.1.0)](examples/github-code-scanning/envfence-sarif.yml) — upload `envfence` findings directly into GitHub's **Security → Code Scanning** tab.

## Development

```bash
git clone https://github.com/how0713/dotenv-guard.git
cd dotenv-guard
uv sync
uv run pytest
uv run ruff check .
```

## License

MIT — see [LICENSE](LICENSE).
