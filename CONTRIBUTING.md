# Contributing to dotenv-guard

Thank you for considering contributing to `dotenv-guard`!

## Local Setup

We use [uv](https://docs.astral.sh/uv/) for dependency management and packaging.

```bash
git clone https://github.com/how0713/dotenv-guard.git
cd dotenv-guard
uv sync
```

## Running Tests & Linters

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Pull Request Guidelines

1. Keep PRs focused on a single bug fix or feature.
2. Add or update unit tests in `tests/` for behavioral changes.
3. Never print or log raw `.env` secret values in error messages or test fixtures.
4. Ensure all CI checks (`pytest` and `ruff`) pass before requesting review.
