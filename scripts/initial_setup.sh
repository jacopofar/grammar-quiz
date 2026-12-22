#!/usr/bin/env bash
# Build the data files and populate an initial SQLite database from a clean checkout.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SQLITE_DB_PATH="${SQLITE_DB_PATH:-$REPO_ROOT/grammar_quiz.sqlite3}"
export SQLITE_DB_PATH

echo "==> grammar-quiz initial setup"
echo "Repository: $REPO_ROOT"
echo "Database: $SQLITE_DB_PATH"

if ! command -v uv >/dev/null 2>&1; then
  echo "Error: uv is required. Install it from https://docs.astral.sh/uv/getting-started/installation/" >&2
  exit 1
fi
if ! command -v pkg-config >/dev/null 2>&1 || ! pkg-config --exists icu-uc; then
  echo "Error: the ICU development library and pkg-config are required to build PyICU." >&2
  echo "On Debian/Ubuntu install them with:" >&2
  echo "  sudo apt-get update && sudo apt-get install -y libicu-dev pkg-config build-essential" >&2
  exit 1
fi

echo "==> [1/5] Installing Python dependencies for the setup scripts"
if ! (cd "$REPO_ROOT" && uv sync --group scripts); then
  echo "Error: uv sync --group scripts failed; check that the ICU development library is installed." >&2
  exit 1
fi

cd "$SCRIPT_DIR"

echo "==> [2/5] Building the Wiktionary base-forms dataset"
echo "    Cache: $SCRIPT_DIR/raw-wiktextract-data.jsonl.gz"
echo "    The raw Wiktextract extract (~2.9 GB) is downloaded when missing or older than 30 days and reused otherwise."
if [ -n "${WIKTEXTRACT_PATH:-}" ]; then
  echo "    Using explicit input: $WIKTEXTRACT_PATH"
  uv run --no-sync python build_lemma_dataset/extract_lemmas.py "$WIKTEXTRACT_PATH" --output-dir "$SCRIPT_DIR"
else
  uv run --no-sync python build_lemma_dataset/extract_lemmas.py --output-dir "$SCRIPT_DIR"
fi

echo "==> [3/5] Generating grammar cards from Tatoeba exports"
echo "    sentences.csv and links.csv are downloaded when missing or older than 7 days and reused otherwise."
uv run --no-sync python generate_cards/generate.py base_forms.jsonl

echo "==> [4/5] Applying database migrations"
PYTHONPATH="$REPO_ROOT" uv run --no-sync python -m backend.migrations "$SQLITE_DB_PATH"

echo "==> [5/5] Populating the database with generated cards"
PYTHONPATH="$SCRIPT_DIR/populate_db" uv run --no-sync python "$SCRIPT_DIR/populate_db/populate_db/populate.py" "$SCRIPT_DIR/universal_cards.jsonl"

echo "==> Setup complete"
echo "Start the backend with: SQLITE_DB_PATH=\"$SQLITE_DB_PATH\" make local-run-backend"
