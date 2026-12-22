# grammar-quiz

Online cloze deletion tool for grammar practice using sentences from Tatoeba.

## Stack

- Backend: Python 3.11+, FastAPI, aiosqlite, Authlib, managed with `uv`
- Frontend: React 19, TypeScript, Vite, npm, Semantic UI CSS classes
- Database: SQLite with WAL mode; migrations in `backend/migrations/`

## Common commands

- Install dependencies: `make local-install`
- Run backend: `make local-run-backend`
- Run frontend: `make local-run-frontend`
- Run tests: `make test-all`
- Backend tests only: `uv run python -m pytest tests`
- Python lint/format checks: `uv run ruff check . && uv run ruff format --check .`
- Python type check: `uv run ty check .`
- Install Git commit hook: `make install-hooks`
- Frontend tests only: `cd frontend && npm test`
- Frontend typecheck/build: `cd frontend && npx tsc --noEmit && npm run build`

## Notes

- Required runtime config is listed in `env.list`; SSO credentials are optional per provider.
- Google and Discord SSO share the generic `account_identity` table.
- `scripts/generate_cards/generate.py` downloads Tatoeba CSVs automatically when missing or older than 7 days.
- Backend tests create a temporary SQLite database automatically.
- Add new SQLite schema changes as numbered migration files in `backend/migrations/`.
- Pre-commit hook runs Ruff lint/format checks and ty type checking on staged Python files.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues for `jacopofar/grammar-quiz` via `gh`. See `docs/agents/issue-tracker.md`.

### Triage labels

Triage uses the default GitHub labels `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout: `CONTEXT.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
