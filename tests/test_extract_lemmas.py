import gzip
import importlib.util
import json
import os
import sys
import time
import types
from pathlib import Path
from typing import Any

EXTRACT_PATH = Path(__file__).resolve().parent.parent / 'scripts' / 'build_lemma_dataset' / 'extract_lemmas.py'


def _load_extract() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location('extract_lemmas_under_test', EXTRACT_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def _entries() -> list[dict[str, Any]]:
    return [
        {
            'word': 'cats',
            'lang': 'English',
            'senses': [{'form_of': [{'word': 'cat'}]}],
        },
        {
            'word': 'alternative',
            'lang': 'English',
            'senses': [{'alt_of': [{'word': 'alternative phrase'}]}],
        },
        {
            'word': 'went',
            'lang': 'English',
            'senses': [
                {'form_of': [{'word': 'go'}]},
                {'form_of': [{'word': 'wend'}]},
            ],
        },
        {
            'word': 'better',
            'lang': 'English',
            'form_of': [{'word': 'good'}],
        },
        {
            'word': 'Häuser',
            'lang': 'German',
            'senses': [{'form_of': [{'word': 'Haus'}]}],
        },
        {
            'word': 'hablo',
            'lang': 'Spanish',
            'senses': [{'inflection_of': 'hablar'}],
        },
        {
            'word': 'parlo',
            'lang': 'Italian',
            'senses': [{'complex_inflection_of': [{'2': 'parlare'}]}],
        },
        {
            'word': 'unusedword',
            'lang': 'English',
            'senses': [{}],
        },
        {
            'word': 'ghost',
            'lang': 'Translingual',
            'senses': [{'form_of': [{'word': 'ghost'}]}],
        },
        {
            'word': 'unmapped',
            'lang': 'Klingon',
            'senses': [{'form_of': [{'word': 'map'}]}],
        },
        {
            'word': 'missing-sense',
            'lang': 'English',
        },
        {
            'lang': 'English',
            'senses': [{'form_of': [{'word': 'redirect'}]}],
        },
    ]


def test_extracts_modern_and_legacy_base_forms(tmp_path):
    extract = _load_extract()
    input_path = tmp_path / 'extract.jsonl'
    input_path.write_text(
        '\n'.join(json.dumps(entry, ensure_ascii=False) for entry in _entries()) + '\n',
        encoding='utf-8',
    )

    base_path, inflections_path = extract.extract_lemmas(
        input_path,
        output_dir=tmp_path,
        unused_name='unused.jsonl',
    )

    base_forms = _jsonl(base_path)
    inflections = _jsonl(inflections_path)
    by_key = {(row['lang'], row['word']): row['base_forms'] for row in base_forms}

    assert by_key[('eng', 'cats')] == ['cat']
    assert by_key[('eng', 'went')] == ['go', 'wend']
    assert by_key[('eng', 'better')] == ['good']
    assert by_key[('deu', 'Häuser')] == ['Haus']
    assert by_key[('spa', 'hablo')] == ['hablar']
    assert by_key[('ita', 'parlo')] == ['parlare']

    assert all(row['lang'] for row in base_forms)
    assert not any(row['word'] in {'alternative', 'ghost', 'unmapped', 'unusedword'} for row in base_forms)

    inflection_by_key = {(row['lang'], row['word']): row['inflections'] for row in inflections}
    assert inflection_by_key[('eng', 'go')] == ['went']
    assert inflection_by_key[('eng', 'wend')] == ['went']
    assert inflection_by_key[('deu', 'Haus')] == ['Häuser']
    assert inflection_by_key[('eng', 'cat')] == ['cats']

    unused = _jsonl(tmp_path / 'unused.jsonl')
    assert [row['word'] for row in unused] == ['alternative', 'unusedword', 'missing-sense']


def test_reads_gzip_compressed_wiktextract(tmp_path):
    extract = _load_extract()
    input_path = tmp_path / 'extract.jsonl.gz'
    with gzip.open(input_path, 'wt', encoding='utf-8') as out:
        out.write(json.dumps({'word': 'mangeais', 'lang': 'French', 'senses': [{'form_of': [{'word': 'manger'}]}]}))
        out.write('\n')

    base_path, _ = extract.extract_lemmas(input_path, output_dir=tmp_path)

    assert _jsonl(base_path) == [{'lang': 'fra', 'word': 'mangeais', 'base_forms': ['manger']}]


def test_cached_wiktextract_is_reused_when_fresh(tmp_path, monkeypatch):
    extract = _load_extract()
    cached = tmp_path / 'raw-wiktextract-data.jsonl.gz'
    cached.write_bytes(b'cached data')
    downloads: list[Path] = []

    def fake_download(url: str, destination: Path) -> None:
        downloads.append(destination)

    monkeypatch.setattr(extract, '_download_url', fake_download)

    result = extract.ensure_wiktextract_data(cached)

    assert result == cached
    assert downloads == []


def test_wiktextract_is_downloaded_when_missing_or_stale(tmp_path, monkeypatch):
    extract = _load_extract()
    downloads: list[Path] = []

    def fake_download(url: str, destination: Path) -> None:
        downloads.append(destination)
        destination.write_bytes(b'fresh data')

    monkeypatch.setattr(extract, '_download_url', fake_download)

    missing = tmp_path / 'cache' / 'raw-wiktextract-data.jsonl.gz'
    assert extract.ensure_wiktextract_data(missing) == missing
    assert missing.read_bytes() == b'fresh data'
    assert downloads == [missing]

    stale = tmp_path / 'stale.jsonl.gz'
    stale.write_bytes(b'old data')
    old_time = time.time() - 60 * 24 * 60 * 60
    os.utime(stale, (old_time, old_time))
    downloads.clear()

    assert extract.ensure_wiktextract_data(stale, max_age=extract.WIKTEXTRACT_DATA_MAX_AGE) == stale
    assert stale.read_bytes() == b'fresh data'
    assert downloads == [stale]


def test_main_uses_downloaded_cache_when_no_input_given(tmp_path, monkeypatch):
    extract = _load_extract()
    downloaded: list[Path] = []

    def fake_download(url: str, destination: Path) -> None:
        downloaded.append(destination)
        with gzip.open(destination, 'wt', encoding='utf-8') as out:
            out.write(json.dumps({'word': 'hablo', 'lang': 'Spanish', 'senses': [{'form_of': [{'word': 'hablar'}]}]}))
            out.write('\n')

    monkeypatch.setattr(extract, '_download_url', fake_download)

    base_path, inflections_path = extract.main(output_dir=tmp_path)

    assert downloaded == [tmp_path / extract.RAW_WIKTEXTRACT_FILENAME]
    assert _jsonl(base_path) == [{'lang': 'spa', 'word': 'hablo', 'base_forms': ['hablar']}]
    assert _jsonl(inflections_path) == [{'lang': 'spa', 'word': 'hablar', 'inflections': ['hablo']}]
