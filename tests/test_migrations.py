import shutil
import sqlite3

import pytest

from backend.migrations import MIGRATIONS_DIR, apply_migrations


def test_fresh_database_is_migrated_and_idempotent(tmp_path):
    db_path = tmp_path / 'fresh.sqlite3'

    assert apply_migrations(db_path) == 4
    assert apply_migrations(db_path) == 4

    conn = sqlite3.connect(db_path)
    try:
        version = conn.execute('PRAGMA user_version').fetchone()[0]
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        indexes = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
        card_columns = {row[1] for row in conn.execute('PRAGMA table_info(card)')}
        anonymous = conn.execute('SELECT COUNT(*) FROM account_internal WHERE id = 1').fetchone()[0]
    finally:
        conn.close()

    assert version == 4
    assert {'language', 'account', 'account_identity', 'card', 'revlog', 'language_sentence_count'} <= tables
    assert {
        'card_user_state_account_next_review_index',
        'revlog_account_review_time_index',
        'card_from_lang_to_lang_index',
    } <= indexes
    assert 'from_cefr' in card_columns
    assert 'revlog_account_id_index' not in indexes
    assert anonymous == 1


def test_additional_migration_applies_on_top_of_baseline(tmp_path):
    migrations_dir = tmp_path / 'migrations'
    migrations_dir.mkdir()
    shutil.copy(MIGRATIONS_DIR / '0001_initial.sql', migrations_dir / '0001_initial.sql')
    (migrations_dir / '0002_extra.sql').write_text(
        'CREATE TABLE extra (id INTEGER PRIMARY KEY);\nINSERT INTO extra (id) VALUES (42);\n',
        encoding='utf-8',
    )
    db_path = tmp_path / 'migrated.sqlite3'

    assert apply_migrations(db_path, migrations_dir) == 2

    conn = sqlite3.connect(db_path)
    try:
        assert conn.execute('PRAGMA user_version').fetchone()[0] == 2
        assert conn.execute('SELECT id FROM extra').fetchall() == [(42,)]
    finally:
        conn.close()


def test_failing_migration_rolls_back_previous_transaction(tmp_path):
    migrations_dir = tmp_path / 'migrations'
    migrations_dir.mkdir()
    shutil.copy(MIGRATIONS_DIR / '0001_initial.sql', migrations_dir / '0001_initial.sql')
    (migrations_dir / '0002_bad.sql').write_text(
        'CREATE TABLE should_roll_back (id INTEGER PRIMARY KEY);\nTHIS IS NOT VALID SQL;\n',
        encoding='utf-8',
    )
    db_path = tmp_path / 'failing.sqlite3'

    with pytest.raises(sqlite3.OperationalError):
        apply_migrations(db_path, migrations_dir)

    conn = sqlite3.connect(db_path)
    try:
        assert conn.execute('PRAGMA user_version').fetchone()[0] == 1
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert 'should_roll_back' not in tables
        assert 'account' in tables
    finally:
        conn.close()


def test_database_newer_than_code_is_rejected(tmp_path):
    db_path = tmp_path / 'newer.sqlite3'
    apply_migrations(db_path)

    conn = sqlite3.connect(db_path)
    conn.execute('PRAGMA user_version = 99')
    conn.close()

    with pytest.raises(RuntimeError, match='newer than'):
        apply_migrations(db_path)
