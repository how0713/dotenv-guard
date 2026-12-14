# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-14

### Added
- Initial CLI with `dotenv-guard check` command.
- Parity validation between `.env` and `.env.example` (missing keys, empty required values, undocumented extra keys).
- Inline `.env.example` directives: `# type: int`, `# type: bool`, `# type: url`, and `# optional`.
- Secret-leak scanner for `.env.example` detecting common token prefixes and high-entropy values without printing raw secrets.
- Rich terminal table output, `--json` output, `--strict`, and `--example-only` modes.
- Pre-commit hook definition and GitHub Actions CI/publish workflows.
