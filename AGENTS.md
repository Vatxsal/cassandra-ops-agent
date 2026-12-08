# AGENTS.md — rules for AI coding assistants in this repo

Project: Cassandra Ops Agent — an agentic server-operations demo (Cassandra + GCP + Gemini + dashboard).
Read `docs/DESIGN.md` before every task. It is the source of truth. If a task conflicts with it, STOP and ask.

## Stack (fixed — do not change or add alternatives)
- Python 3.11, one package `src/opsagent/`, synchronous code only (no asyncio).
- Cassandra 5.0 via `cassandra-driver`. Schema lives in `db/schema.cql` (do NOT edit it unless the task says so).
- FastAPI + uvicorn for the API. Pydantic v2 models. `pydantic-settings` for config.
- LLM via `google-genai` (Vertex AI) behind the `LLMClient` interface. `LLM_MODE=mock` must always work offline.
- Dashboard: Next.js (App Router) + TypeScript + Tailwind + Recharts, in `dashboard/`.
- Tests: pytest. Lint/format: ruff.

## Working rules
1. Do ONE task per session, exactly as asked. No extra features, no refactors outside the task scope.
2. Before coding, list the files you will create or change. After coding, run the task's acceptance commands and show their output.
3. Never run destructive commands (rm -rf, docker volume prune, DROP KEYSPACE, git reset --hard, force push) without asking me first.
4. Ask before adding any dependency that is not already in `pyproject.toml`.
5. Never hardcode secrets, project IDs or hostnames. Read config from the environment through `src/opsagent/config.py`. Update `.env.example` whenever you add a variable.
6. Never build CQL with string formatting. Use prepared statements.
7. All timestamps are timezone-aware UTC.
8. Every function that touches Cassandra lives in `src/opsagent/db/repo.py`. Other modules call repo functions only.
9. Type hints everywhere, short docstrings, small functions. No dead code, no leftover TODO stubs.
10. If something is unclear, ask a question instead of guessing.
11. Finish with a summary: files changed, how to run it, what to test next. Do NOT start the next task.

## Commands
- Setup: `python3.11 -m venv .venv`, activate it, then `pip install -e ".[dev]"`
- Cassandra: `docker compose up -d` (wait until healthy)
- Init schema: `python -m opsagent.db.init`
- Tests: `pytest` (unit) · `pytest -m integration` (needs Cassandra running)
- Lint: `ruff check . && ruff format .`
