# grammar-quiz
Online cloze deletion tool focused on grammar


[![CI](https://github.com/jacopofar/grammar-quiz/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/jacopofar/grammar-quiz/actions/workflows/ci.yml)

This is a project for the [Kodoeba event](https://blog.tatoeba.org/2020/05/announcing-kodoeba-1.html) organized
by Tatoeba.

This project aims at using the vast sentence database of Tatoeba to generate grammar exercises, in particular cloze
deletions, that can be used both to study and to evaluate the usage of a language.

This project will be completely FOSS and the produced data will be published when possible and non-personal
(e.g. user account data).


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
