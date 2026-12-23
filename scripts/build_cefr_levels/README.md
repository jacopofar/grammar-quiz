This script assigns estimated CEFR levels (A1–C2) to English Tatoeba sentences and
caches them in a SQLite file for the card-generation step.

It uses `cefrpy` with a spaCy `en_core_web_sm` pipeline.
Tokens are POS-tagged, named entities in configured categories are skipped, and
the maximum word level in the sentence determines the sentence level.

# Usage

From the repository root, the normal setup command runs it automatically:

    make initial-setup

Or run it directly from the `scripts` directory:

    cd scripts/build_cefr_levels
    uv run python compute_cefr_levels.py ../sentences.csv --output ../english_cefr.sqlite

This directory is a separate uv project pinned to Python 3.13 because spaCy's
available wheels do not support newer Python versions right now.
The uv project installs the matching spaCy model `en_core_web_sm` and `cefrpy`;
the main project's test environment does not need them.

Notice that this setup is only for the initial setup, once cards are generated
you don't need SpaCy, cefrpy or anything.

The SQLite cache stores a hash of each sentence's text alongside its level. Re-running
the script skips unchanged sentences and reuses the cache, while new or edited
sentences are computed and updated. Use `--recompute` to ignore cached levels, or
`--language` to choose a different Tatoeba language code. The first full English run
is intentionally a long-running batch job, but once imported the database is
small and reasonably fast.
