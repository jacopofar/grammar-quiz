# grammar-quiz
Online cloze deletion tool focused on grammar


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

First you need to import the Tatoeba data into a local SQLite DB. Look at the `scripts` folder for the various steps
 and relative instructions. There are a few steps:
 * build the lemma dataset, using a dump of en.wiktionary to extract lists of inflected words
 * generate the cards from an export of Tatoeba sentences
 * Load the cards into a database, this step is incremental and can also update an existing database

### Run locally

To run locally you need Python 3.11 or later, uv, node.js 20.19 or later, npm and make.
Python dependencies are declared in `pyproject.toml` and locked in `uv.lock`; uv manages the virtual environment automatically.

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
