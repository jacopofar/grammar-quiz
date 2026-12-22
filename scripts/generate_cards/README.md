This script processes the [sentence and links files provided by Tatoeba](https://tatoeba.org/downloads) and builds
a collection of "grammar flashcards" in TSV and JSONL format.

The clozes are generated using word frequency to determine which words should be covered, assuming the most frequent
tokens have a grammatical role (articles, preposition, etc.).

The TSV file can be filtered for the desired language and imported in Anki, whiel the JSONL contains more metadata and
can be later imported in a database or further processed.

## How to run

You need Python 3.11 or later and uv. The script also needs `base_forms.jsonl`, produced by the
`build_lemma_dataset` step (or by `make initial-setup`). The script downloads `sentences.csv` and `links.csv`
automatically when they are missing or older than 7 days, and reuses fresh copies otherwise.

## ICU component
To perform word segmentation the [ICU library](https://site.icu-project.org/) is used.
This requires ICU to be installed first.
The exact installation procedure depends on the system, you'll have to look at the site and be ready to search
on the internet.

However, here is how I installed it on __macOS Catalina__:

* `brew install intltool icu4c gettext` to install the packages using Brew, may be already installed
* `export ICU_VERSION=67` to set the library version
* `export CFLAGS=-I/usr/local/opt/icu4c/include LDFLAGS=-L/usr/local/opt/icu4c/lib` to make the library accessible
* `export PKG_CONFIG_PATH="/usr/local/opt/icu4c/lib/pkgconfig"` to allow pyICU build to find the package
* `export PATH=/usr/local/opt/icu4c/bin:$PATH` to allow pyICU build to run icu-config

On __Debian/Ubuntu__ (used in the Docker image for the whole project):

* `apt-get update && apt-get install libicu-dev gettext`

should be enough (tested with the official Python 3.8 docker image, based on Debian).

Then you can proceed with the Python dependencies installation.

## Install the Python dependencies

Install the script dependencies with uv:

    uv sync --group scripts

Then, run `uv run --group scripts python generate.py base_forms.jsonl` to produce the JSONL and TSV files.
Custom paths can still be passed as `sentences.csv links.csv base_forms.jsonl`; the Tatoeba CSVs are downloaded to
those paths when missing or older than 7 days.

The script performs a basic tokenization for Chinese (Mandarin) and Japanese. It does not do full morphological
analysis; it attaches base-form hints from the Wiktionary dataset when a token has an unambiguous match.
