# Repository Guidelines

## Project Structure

ShadowAPM’s FastAPI backend lives in `backend/app/`. Register routers in `main.py`, define endpoints in `routers/`, and keep SQLAlchemy models in `models/` and Pydantic request and response schemas in `schemas/`. For database schema changes, include an Alembic revision in `backend/migrations/versions/`. Tests live in `backend/tests/`.

Read the latest entry in `PROJECT_PROGRESS.md` for the current stage and outstanding decisions. Record only verified results when updating it.

## Local Development

Run commands from the repository root with a Python virtual environment active. The backend has no separate build step.

- `python -m pip install -r backend/requirements.txt` installs pinned dependencies.
- For first-time setup, copy `.env.example` to `.env` and set the `SHADOWAPM_DB_*` values for your local PostgreSQL database. Keep credentials out of Git.
- `python -m alembic upgrade head` applies pending migrations to the configured database.
- `python -m uvicorn backend.app.main:app --reload` starts the development server. Check `/health` and explore endpoints at `/docs`.

## Coding Style and Naming

Use four-space indentation, type annotations for endpoint parameters, and absolute imports from `backend.app`. Use `snake_case` for modules and functions and `PascalCase` for classes. Follow the registry schema pattern with names such as `RegisteredAPICreate`, `RegisteredAPIRead`, and `RegisteredAPIUpdate`. No formatter or linter is configured.

## Testing

Run `python -m pytest` for the full suite or `python -m pytest backend/tests/test_registry.py -q` for registry changes. Name files `test_<module>.py` and functions `test_<behavior>`. Use the `client` fixture from `conftest.py` for API tests. It creates a fresh in-memory SQLite database per test. Cover successful requests, invalid inputs, and conflicts. No coverage threshold is configured.

## Experiment Safety

Review `docs/STAGE_0_ARCHITECTURE_AND_SAFETY.md` before changing traffic handling. Keep fault injection confined to the sandbox. Production responses must never wait for telemetry or replay.

## Commits and Pull Requests

Follow recent commits with a lowercase prefix and a short imperative summary, such as `feat: add registry filtering` or `docs: clarify local setup`. In pull requests, describe the behavior change, link related issues, list test commands and results, and flag migration or sandbox safety implications.
