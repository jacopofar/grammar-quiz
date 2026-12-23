import asyncio
import os
import sqlite3

from backend.dbutil import PER_CONNECTION_PRAGMAS, _open_connection, get_sql


def test_connection_pragmas_keep_safety_and_do_not_switch_journal_mode():
    assert not any('journal_mode' in pragma.lower() for pragma in PER_CONNECTION_PRAGMAS)

    async def read_pragmas():
        conn = await _open_connection()
        try:
            values = {}
            for name in ('busy_timeout', 'foreign_keys', 'synchronous', 'journal_mode'):
                cursor = await conn.execute(f'PRAGMA {name}')
                row = await cursor.fetchone()
                await cursor.close()
                assert row is not None
                values[name] = row[0]
            return values
        finally:
            await conn.close()

    values = asyncio.run(read_pragmas())

    assert values['busy_timeout'] == 5000
    assert values['foreign_keys'] == 1
    assert values['synchronous'] == 1
    assert values['journal_mode'] == 'wal'


def test_study_and_stats_queries_use_expected_indexes():
    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    try:
        expired_plan = [
            str(row[-1])
            for row in conn.execute(
                'EXPLAIN QUERY PLAN ' + get_sql('get_expired_cards'),
                {
                    'account_id': 1,
                    'target_lang': 'deu',
                    'source_langs': '["eng"]',
                    'limit': 20,
                    'cefr_levels': '[]',
                    'filter_cefr': 0,
                },
            )
        ]
        stats_plan = [
            str(row[-1])
            for row in conn.execute(
                'EXPLAIN QUERY PLAN ' + get_sql('get_user_stats'),
                {'account_id': 1},
            )
        ]
    finally:
        conn.close()

    assert any('card_user_state_account_next_review_index' in step for step in expired_plan), expired_plan
    assert any('revlog_account_review_time_index' in step for step in stats_plan), stats_plan
