# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.6.1] - 2026-12-23

### Fixed
- Reformatted `tests/test_cli.py` to satisfy `ruff format --check .` and restore green CI status on `main`.

### Changed
- Updated pre-commit, GitHub Action, and example workflow references to `v0.6.1`.

## [0.6.0] - 2026-12-21

### Added
- Inline `# type: port` (integers `1`–`65535`) and `# type: email` validation types in `.env.example`.
- Inline `# regex: <pattern>` validation directive (`INVALID_REGEX` error code, plus safe `INVALID_REGEX_RULE` reporting for malformed patterns).
- Placeholder detection in `envfence check` (`PLACEHOLDER_VALUE`): flags unreplaced markers (`changeme`, `your_`, `<...>`, `replace_me`, `xxxx`, etc.) and sensitive keys reusing non-empty `.env.example` defaults, while skipping local development defaults (`localhost`, `127.0.0.1`, `sk_test_`). Reported as a warning by default and upgraded to an error under `--strict`.

### Changed
- Updated pre-commit, GitHub Action, and example workflow references to `v0.6.0`.

## [0.5.2] - 2026-12-20

### Added
- Ready-to-copy `examples/` covering FastAPI + `pydantic-settings` and GitHub Code Scanning (SARIF 2.1.0).
- Commands overview table and sample terminal report output in `README.md`.

### Changed
- Expanded PyPI package description and search keywords (`dotenv-linter`, `env-validation`, `secret-scanner`, `sarif`, `github-action`, `pydantic-settings`).
- Updated pre-commit, GitHub Action, and example workflow references to `v0.5.2`.

## [0.5.1] - 2026-12-19

### Added
- `action.yml` now supports `sarif-file` (writing SARIF 2.1.0 output for GitHub Code Scanning) and `run-doctor` (running `envfence doctor` hygiene checks in CI).

### Changed
- Standardized all CLI examples in `README.md` to use `envfence` and updated pre-commit / GitHub Action snippets to `v0.5.1`.

## [0.5.0] - 2026-12-18

### Added
- New `envfence doctor` command for repository `.env` hygiene checks: verifies `.gitignore` covers `.env`, detects `.env` / `.env.local` accidentally tracked by Git (`git ls-files`), and reports duplicate keys with line numbers (never printing raw secret values).
- `--json` output mode for `envfence doctor` in CI pipelines.

### Changed
- Updated Rich terminal table title from `dotenv-guard report` to `envfence report`.

## [0.4.0] - 2026-12-16

### Added
- Inline `# enum: val1, val2, ...` validation directive in `.env.example` (`INVALID_ENUM` error code).
- Static AST support for `pydantic-settings` (`BaseSettings` subclasses, `Field(default=...)`, and `model_config = SettingsConfigDict(env_prefix=...)`) in `envfence init`.
- SARIF 2.1.0 output (`envfence check --sarif`) for direct integration with GitHub Code Scanning.

## [0.3.0] - 2026-12-16

### Added
- `pyproject.toml` configuration support via `[tool.envfence]` (`env`, `example`, `strict`, `ignore_keys`) using Python's built-in `tomllib`.
- New `envfence diff <left> <right>` command to compare two `.env` files by key status (`only_left`, `only_right`, `changed`, `same`) without ever printing raw secret values, with `--show-same`, `--fail-on-diff`, and `--json`.
- Expanded secret-leak detection patterns for Anthropic (`sk-ant-`), Stripe live keys (`sk_live_` / `rk_live_`), and Hugging Face (`hf_`) tokens.

## [0.2.0] - 2026-12-14

### Added
- New `envfence init` command using Python's built-in `ast` module to statically scan source files for `os.getenv`, `os.environ.get`, and `os.environ["..."]` references.
- Support for `--dry-run`, `--merge` (preserving existing comments and rules while appending new keys), and `--force` modes in `envfence init`.
- Automatic skipping of `.venv`, `.git`, `__pycache__`, `build`, `dist`, and `node_modules` during source scanning.

## [0.1.0] - 2026-12-14

### Added
- Initial CLI with `dotenv-guard check` command.
- Parity validation between `.env` and `.env.example` (missing keys, empty required values, undocumented extra keys).
- Inline `.env.example` directives: `# type: int`, `# type: bool`, `# type: url`, and `# optional`.
- Secret-leak scanner for `.env.example` detecting common token prefixes and high-entropy values without printing raw secrets.
- Rich terminal table output, `--json` output, `--strict`, and `--example-only` modes.
- Pre-commit hook definition and GitHub Actions CI/publish workflows.
