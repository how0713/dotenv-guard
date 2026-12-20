# FastAPI + `pydantic-settings` Example

This example shows how `envfence` pairs with `pydantic-settings` (`BaseSettings`) to keep `.env.example` in sync and catch leaked secrets before code is committed.

## Try It Locally

```bash
# 1. Discover env vars directly from settings.py (no runtime import needed)
envfence init --path examples/fastapi-pydantic --dry-run

# 2. Audit .env.example for accidentally committed API keys
envfence check --example examples/fastapi-pydantic/.env.example --example-only

# 3. Validate a local .env against inline # type: and # enum: rules
envfence check --example examples/fastapi-pydantic/.env.example --env .env
```
