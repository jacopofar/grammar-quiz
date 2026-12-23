import importlib.util
import json
import logging
import sqlite3
import sys
from pathlib import Path
from typing import Any

from backend.migrations import apply_migrations

ROOT = Path(__file__).resolve().parent.parent
POPULATE_DB_ROOT = ROOT / 'scripts' / 'populate_db'
POPULATE_PATH = POPULATE_DB_ROOT / 'populate_db' / 'populate.py'


def _load_populate() -> Any:
    if str(POPULATE_DB_ROOT) not in sys.path:
        sys.path.insert(0, str(POPULATE_DB_ROOT))
    spec = importlib.util.spec_from_file_location('populate_db_under_test', POPULATE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _card(
    from_id: int,
    to_id: int,
    from_txt: str = 'from text',
    from_lang: str = 'eng',
    to_lang: str = 'deu',
    from_cefr: str | None = None,
) -> dict[str, Any]:
    return {
        'from_lang': from_lang,
        'to_lang': to_lang,
        'from_id': from_id,
        'to_id': to_id,
        'from_txt': from_txt,
        'original_txt': 'original text',
        'resulting_tokens': ['from', ' ', 'text'],
        'from_cefr': from_cefr,
    }


def _write_cards(path: Path, cards: list[dict[str, Any]], extra_lines: list[str] | None = None) -> None:
    lines = [json.dumps(card) for card in cards]
    if extra_lines:
        lines.extend(extra_lines)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def test_ingest_summarizes_unsupported_languages_and_malformed_rows(tmp_path, caplog):
    populate = _load_populate()
    db_path = tmp_path / 'test.sqlite3'
    apply_migrations(db_path)
    conn = sqlite3.connect(db_path, isolation_level=None)
    populate.configure_connection(conn)
    languages = populate.store_language_codes(conn)
    populate.create_staging_table(conn)

    cards_path = tmp_path / 'cards.jsonl'
    _write_cards(
        cards_path,
        [
            _card(1, 2),
            _card(3, 4, from_txt='SECRET_ROW_TEXT', from_lang='deu', to_lang='tok'),
            _card(5, 6, from_lang='fra', to_lang='swc'),
            _card(7, 8, from_lang='tok', to_lang='swc'),
            _card(9, 10),
        ],
        extra_lines=[
            'not json',
            json.dumps({'from_lang': 'eng'}),
            json.dumps({'from_lang': 'eng', 'to_lang': 'deu', 'from_id': 11, 'to_id': 12}),
        ],
    )

    caplog.set_level(logging.INFO)
    stats = populate.ingest_cards_file(conn, str(cards_path), languages)

    assert stats.total_rows == 8
    assert stats.staged_rows == 2
    assert stats.skipped_unsupported == 3
    assert stats.skipped_malformed == 3
    assert stats.unsupported_languages == {'swc': 2, 'tok': 2}
    staged_count = conn.execute('SELECT COUNT(*) FROM card_stg').fetchone()[0]
    conn.close()
    assert staged_count == 2

    assert 'Skipped 3 cards whose language code is not in the supported language list' in caplog.text
    assert 'tok (2 cards)' in caplog.text
    assert 'swc (2 cards)' in caplog.text
    assert 'Skipped 3 malformed rows' in caplog.text
    assert 'SECRET_ROW_TEXT' not in caplog.text


def test_main_logs_import_summary_and_merge_counts(tmp_path, monkeypatch, caplog):
    populate = _load_populate()
    db_path = tmp_path / 'test.sqlite3'
    apply_migrations(db_path)
    monkeypatch.setenv('SQLITE_DB_PATH', str(db_path))
    cards_path = tmp_path / 'cards.jsonl'

    _write_cards(
        cards_path,
        [
            _card(1, 2, from_txt='First'),
            _card(3, 4, from_txt='Second'),
            _card(5, 6, from_lang='deu', to_lang='tok'),
        ],
    )
    caplog.set_level(logging.INFO)
    populate.main(str(cards_path))

    assert (
        'Import summary: 3 rows read, 2 cards inserted, 0 cards updated, '
        '0 cards deleted, 1 rows skipped; 2 cards in database'
    ) in caplog.text
    conn = sqlite3.connect(db_path)
    rows = conn.execute('SELECT from_id, from_txt FROM card ORDER BY from_id').fetchall()
    conn.close()
    assert rows == [(1, 'First'), (3, 'Second')]

    caplog.clear()
    _write_cards(
        cards_path,
        [
            _card(1, 2, from_txt='First changed', from_cefr='A1'),
            _card(7, 8, from_txt='Third'),
        ],
    )
    populate.main(str(cards_path))

    assert (
        'Import summary: 2 rows read, 1 cards inserted, 1 cards updated, '
        '1 cards deleted, 0 rows skipped; 2 cards in database'
    ) in caplog.text
    conn = sqlite3.connect(db_path)
    rows = conn.execute('SELECT from_id, from_txt, from_cefr FROM card ORDER BY from_id').fetchall()
    counts = dict(
        conn.execute(
            """
        SELECT l.iso693_3, lsc.sentence_count
        FROM language l JOIN language_sentence_count lsc ON lsc.language_id = l.id
        """
        ).fetchall()
    )
    conn.close()
    assert rows == [(1, 'First changed', 'A1'), (7, 'Third', None)]
    assert counts == {'eng': 2, 'deu': 2}
