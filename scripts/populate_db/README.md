Script to initialize the database with the card data.

Once you used the `generate_cards` script you'll want to put them in a DB to run the web app.

First, create a local SQLite database file and apply the schema:

    sqlite3 grammar_quiz.sqlite3 < schema.sql

If the `sqlite3` command is not installed, you can use Python instead:

    python3 -c "import sqlite3; conn = sqlite3.connect('grammar_quiz.sqlite3'); conn.executescript(open('schema.sql').read()); conn.close()"

Then, install the dependencies with uv:

    uv sync

Run with

    export SQLITE_DB_PATH=grammar_quiz.sqlite3
    export PYTHONPATH=.
    uv run python populate_db/populate.py universal_cards.jsonl

This script processes the [sentence and links files provided by Tatoeba](https://tatoeba.org/downloads) and builds
a collection of "grammar flashcards" in TSV and JSONL format.

The clozes are generated using word frequency to determine which words should be covered, assuming the most frequent
tokens have a grammatical role (articles, preposition, etc.).

The TSV file can be filtered for the desired language and imported in Anki, whiel the JSONL contains more metadata and
can be later imported in a database or further processed.
