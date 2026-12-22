Script to apply the database schema and import generated cards into SQLite.

From a clean checkout, run `make initial-setup` from the repository root; it builds the base forms, generates the
cards, applies migrations, and populates the database. To run this step manually after generating
`scripts/universal_cards.jsonl`, run from the repository root:

    export SQLITE_DB_PATH=grammar_quiz.sqlite3
    uv run python -m backend.migrations "$SQLITE_DB_PATH"
    PYTHONPATH=scripts/populate_db uv run python scripts/populate_db/populate_db/populate.py scripts/universal_cards.jsonl

`SQLITE_DB_PATH` defaults to `grammar_quiz.sqlite3` in the current directory. The population step is incremental:
it adds new cards, updates changed cards, and removes cards that are no longer present, while preserving existing
review history and notes for cards that remain.
