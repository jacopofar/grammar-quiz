# this script can create an initial DB and populate it
# is supposed to run in the same container of the app
apt-get update && apt-get install -y libicu-dev pkg-config sqlite3
uv sync --group scripts
uv run --no-sync python generate_cards/generate.py base_forms.jsonl
# define the schema
sqlite3 "$SQLITE_DB_PATH" < populate_db/schema.sql
# now populate the DB
PYTHONPATH=populate_db/ uv run --no-sync python populate_db/populate_db/populate.py universal_cards.jsonl
