# grammar-quiz
Online cloze deletion tool focused on grammar

__Try it live__ at: https://jacopofarina.eu/grammarquiz/app/

[![CI](https://github.com/jacopofar/grammar-quiz/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/jacopofar/grammar-quiz/actions/workflows/ci.yml)

This is a project for the [Kodoeba event](https://blog.tatoeba.org/2020/05/announcing-kodoeba-1.html) organized
by Tatoeba.

This project aims at using the vast sentence database of Tatoeba to generate grammar exercises, in particular cloze
deletions, that can be used both to study and to evaluate the usage of a language.

This project will be completely FOSS and the produced data will be published when possible and non-personal
(e.g. user account data).

The application code is released under the [MIT License](LICENSE). Sentence data comes from Tatoeba and is subject to
Tatoeba's terms and the licenses of individual sentences (primarily CC BY 2.0 FR).


## How to run

Before anything you need to process Tatoeba data into cards to show.

This import also reads a Wiktionary extraction to get the base form of words, and loads the cards
into a local SQLite database.

### Prerequisites

To run the backend and data scripts you need Python 3.11 or later (managed by uv) and
[uv](https://docs.astral.sh/uv/getting-started/installation/). Word segmentation for card generation uses
`icu4py`, whose wheels embed ICU, (so no system ICU, `pkg-config`, or C compiler is required as in previous version).

To run the frontend you also need node.js 20.19 or later and npm.

### Populate the database

From a clean checkout at the repository root, run:

    make initial-setup

This runs `scripts/initial_setup.sh`, which:

* installs the script Python dependencies with `uv sync --group scripts`
* downloads the raw Wiktextract extract from Kaikki.org (`raw-wiktextract-data.jsonl.gz`, about 2.9 GB) into
  `scripts/` when missing or older than 30 days, or reuses the existing one
* extracts `scripts/base_forms.jsonl` and `scripts/inflections.jsonl`
* downloads the Tatoeba `sentences.csv` and `links.csv` exports into `scripts/` when missing or older than 7 days,
  or reuses the existing one
* estimates and caches CEFR levels for English sentences in `scripts/english_cefr.sqlite` using a separate Python
  3.13 uv project with spaCy and `cefrpy` (unchanged sentences reuse the cache)
* generates `scripts/universal_cards.jsonl` and `scripts/universal_cards.tsv`
* applies pending SQLite migrations and populates `grammar_quiz.sqlite3` in the repository root (or the path in
  `SQLITE_DB_PATH`)

The CEFR calculation is a long-running one-time step; later setup runs reuse cached sentence levels. See
`scripts/build_cefr_levels/README.md` for details.

Set `WIKTEXTRACT_PATH=/path/to/raw-wiktextract-data.jsonl.gz` to process an existing Wiktextract file instead of
downloading and caching one, or set `SQLITE_DB_PATH=/path/to/database.sqlite3` to choose the database path. More
details for each stage are in the README files under `scripts/`.

### Run locally

Use `make local-install` to install the dependencies for the frontend and backend.
With `make local-run-backend` the backend will listen at port 8000 and reload on change, then
`make local-run-frontend` will start the frontend server at port 3000, forwarding API calls to the port 8000 to
make developing as simple and quick as possible.

### Run using Docker

You need to set up the environment variables listed in the `env.list` file. The easiest way is probably to use
the [dotenv CLI](https://github.com/venthur/dotenv-cli) tool.
Use `make build-docker-image` to build the Docker image, then run it with

    dotenv docker run --name grammarquiz --env-file env.list -p 8000:8000 grammarquiz:latest

`SQLITE_DB_PATH` in `env.list` must point to the SQLite database file. When running the app in Docker, make sure
that file (or its containing directory) is mounted into the container.

### Database backup and restore

SQLite runs in WAL mode. Copying only the `.sqlite3` file while the app is running can miss recent writes in the
`-wal` file or produce an inconsistent backup.

For a safe online backup while the service keeps running, use SQLite's backup API:

    python3 -c "import sqlite3; src = sqlite3.connect('grammar_quiz.sqlite3'); dst = sqlite3.connect('grammar_quiz-backup.sqlite3'); src.backup(dst); dst.close(); src.close()"

The `sqlite3` CLI equivalent, if installed, is `sqlite3 grammar_quiz.sqlite3 ".backup 'grammar_quiz-backup.sqlite3'"`.
Verify the backup with `sqlite3 grammar_quiz-backup.sqlite3 "PRAGMA integrity_check;"` when the CLI is available.

If you instead copy files manually, stop the service first so the database is closed cleanly. Copy the `.sqlite3`
file and any `-wal`/`-shm` sidecar files alongside it; never copy only the main file while the app is running.

To restore:

1. Stop the app.
2. Replace the database file with the backup.
3. Remove any stale `-wal` and `-shm` files left beside the database.
4. Start the app. Pending migrations are applied automatically at startup.

## Test

To test use `make local-install` and then `make test-all`. Backend tests create a temporary SQLite database
automatically.

Python linting, formatting, and type checks can be run with:

    uv run ruff check .
    uv run ruff format --check .
    uv run ty check .

`make local-install` also installs a Git pre-commit hook that runs Ruff and ty on staged Python files. To install the
hook without reinstalling dependencies, run `make install-hooks`.

## Roadmap

You can see the planned roadmap and the progress in the project issues, organized in weekly milestones.
