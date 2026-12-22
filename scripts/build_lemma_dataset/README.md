This script builds the base-forms dataset used to add dictionary-form hints to cloze cards.
For each Tatoeba language, it records inflected words and the base form(s) Wiktionary links them to.
Words with multiple possible base forms are kept in the JSONL output and ignored by the card generator, which only
uses unambiguous matches.

# Data source and processing

The input is the English Wiktionary machine-readable extraction published by
[Kaikki.org](https://kaikki.org/dictionary/rawdata.html) (generated with
[Wiktextract](https://github.com/tatuylonen/wiktextract)):

    https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz

The file is about 2.9 GB compressed and is updated roughly weekly. The script downloads it into the output directory
as `raw-wiktextract-data.jsonl.gz` when missing or older than 30 days. A fresh cached file is reused without
downloading it again. You can also process an existing extract directly by passing its path (plain or
gzip-compressed JSONL):

    cd scripts
    uv run --group scripts python build_lemma_dataset/extract_lemmas.py /path/to/raw-wiktextract-data.jsonl.gz

Or let it download and cache the current extract:

    cd scripts
    uv run --group scripts python build_lemma_dataset/extract_lemmas.py

Both forms write the following files in the current directory by default (`--output-dir` changes the target
directory):

* __base_forms.jsonl__, mapping words with the possible base forms for a language
* __inflections.jsonl__, mapping base forms with their inflections for a language

The extractor reads the modern Wiktextract `form_of` field and still accepts the older `inflection_of` and
`complex_inflection_of` fields. Alternative-form links (`alt_of`) are ignored because they often connect unrelated
words to phrases and produce misleading cloze hints. Only languages mapped to Tatoeba ISO 639-3 codes are included,
and the output lists are sorted so repeated runs on the same extract produce the same files.

Pass `--write-unused` to also write __unused.jsonl__ with mapped-language entries that had no base forms. This is
useful for troubleshooting, but the file is large. Use `--max-age-days` to change the 30-day cache lifetime, or
delete the cached file to force a fresh download.

The complete setup flow, including Tatoeba downloads and database population, is run by `make initial-setup` from
the repository root; see the root README for details.

Note that Wiktextract could change the format in the future, this works at 2026-12-22 and didn't change much
in the last year.
