This script processes the [sentence and links files provided by Tatoeba](https://tatoeba.org/downloads) and builds
a collection of "grammar flashcards" in TSV and JSONL format.

The clozes are generated using word frequency to determine which words should be covered, assuming the most frequent
tokens have a grammatical role (articles, preposition, etc.).

The TSV file can be filtered for the desired language and imported in Anki, while the JSONL contains more metadata
and can be later imported in a database or further processed.

## How to run

You need Python 3.11 or later and uv. The script also needs `base_forms.jsonl`, produced by the
`build_lemma_dataset` step (or by `make initial-setup`). The script downloads `sentences.csv` and `links.csv`
automatically when they are missing or older than 7 days, and reuses fresh copies otherwise.
If `english_cefr.sqlite` from `build_cefr_levels` is present, English source cards receive a `from_cefr` level;
pass `--cefr-levels PATH` to use a different cache file. `--download-tatoeba-only` downloads/caches the Tatoeba
exports and exits.

## Word segmentation

Word segmentation uses [icu4py](https://pypi.org/project/icu4py/), which wraps ICU's `BreakIterator`.
`icu4py` publishes self-contained wheels for CPython 3.11 through 3.15 on Linux, macOS, and Windows that embed
ICU4C, so no system ICU library or development headers are needed. It replaces PyICU, which required building
against a system-installed ICU via `pkg-config` and a compiler.

The tradeoff is a larger wheel (about 15 MB compressed) because ICU is bundled. `icu4py` is MIT licensed and its
wheels embed ICU4C under the Unicode license.

## Install the Python dependencies

Install the script dependencies with uv:

    uv sync --group scripts

Then, run `uv run --group scripts python generate.py base_forms.jsonl` to produce the JSONL and TSV files.
Custom paths can still be passed as `sentences.csv links.csv base_forms.jsonl`; the Tatoeba CSVs are downloaded to
those paths when missing or older than 7 days.

The script performs a basic tokenization for Chinese (Mandarin) and Japanese. It does not do full morphological
analysis; it attaches base-form hints from the Wiktionary dataset when a token has an unambiguous match.
