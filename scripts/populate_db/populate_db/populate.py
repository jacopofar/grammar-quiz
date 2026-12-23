import argparse
import json
import logging
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from os import environ
from time import time

from populate_db.iso693_3 import ISO_693_3

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s %(levelname)s: %(message)s',
)

logger = logging.getLogger(__name__)


@dataclass
class IngestStats:
    total_rows: int = 0
    staged_rows: int = 0
    skipped_unsupported: int = 0
    skipped_malformed: int = 0
    unsupported_languages: dict[str, int] = field(default_factory=dict)


@dataclass
class MergeStats:
    deleted: int = 0
    updated: int = 0
    inserted: int = 0
    final_count: int = 0


@contextmanager
def transaction(conn: sqlite3.Connection):
    conn.execute('BEGIN IMMEDIATE')
    try:
        yield
    except BaseException:
        conn.execute('ROLLBACK')
        raise
    else:
        conn.execute('COMMIT')


def configure_connection(conn: sqlite3.Connection):
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA busy_timeout=5000')
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA synchronous=NORMAL')
    conn.execute('PRAGMA journal_mode=WAL')


def store_language_codes(conn: sqlite3.Connection) -> dict[str, int]:
    """Update the language codes and return the code -> id dictionary.

    The DB is updated if the name changed or a language is new.

    If a language is in the DB but not in the hardcoded list, an exception is raised.

    Returns
    -------
    Dict[str, int]
        A dictionary mapping the ISO code of a language with its ID

    Raises
    ------
    ValueError
        In case a language was in the DB but not in the hardcoded list
    """
    languages_ids = {}  # ISO -> (id, name)
    max_id = 0
    with transaction(conn):
        res = conn.execute('SELECT id, name, iso693_3 FROM language').fetchall()
        for lng in res:
            languages_ids[lng['iso693_3']] = (lng['id'], lng['name'])
            max_id = max(max_id, lng['id'])

    gone_languages = set(languages_ids.keys()).difference(ISO_693_3.keys())
    if len(gone_languages) > 0:
        raise ValueError(f'Some languages are in the DB but are unknow! They are {gone_languages}')

    with transaction(conn):
        for iso, name in ISO_693_3.items():
            if iso in languages_ids:
                pre_name = languages_ids[iso][1]
                # different name? update it
                if pre_name != name:
                    logger.info(f'Language with ISO {iso} is now named {name} instead of {pre_name}')
                    conn.execute(
                        """UPDATE language
                            SET name = ?
                            WHERE iso693_3 = ?
                        """,
                        (name, iso),
                    )
            else:
                # not there, insert it
                max_id += 1
                logger.info(f'New language, {iso} => {name} will have id {max_id}')
                languages_ids[iso] = (max_id, name)
                conn.execute(
                    """INSERT INTO language(
                        id,
                        iso693_3,
                        name)
                        VALUES (?, ?, ?)""",
                    (max_id, iso, name),
                )

    return {iso: id_ for iso, (id_, _) in languages_ids.items()}


def create_staging_table(conn: sqlite3.Connection):
    """Create a staging table for the cards, empties it if it exists.

    Note that the table is unlogged, so it's supposed to be used for this
    operation only, then lost.
    """
    with transaction(conn):
        conn.execute('DROP TABLE IF EXISTS card_stg')
    with transaction(conn):
        conn.execute("""
        CREATE TABLE card_stg (
            from_lang    INTEGER NOT NULL,
            to_lang      INTEGER NOT NULL,
            from_id      INTEGER NOT NULL,
            to_id        INTEGER NOT NULL,
            from_txt     TEXT    NOT NULL,
            original_txt TEXT    NOT NULL,
            to_tokens    TEXT    NOT NULL,
            from_cefr    TEXT,
            PRIMARY KEY (from_id, to_id)
        )
        """)


def delete_staging_table(conn: sqlite3.Connection):
    """Delete the staging table."""
    with transaction(conn):
        conn.execute('DROP TABLE card_stg')


def ingest_cards_file(
    conn: sqlite3.Connection,
    jsonl_file: str,
    languages_ids: dict[str, int],
) -> IngestStats:
    """Insert a cards file in the staging table card_stg."""
    stats = IngestStats()
    pending = []
    last_update = time()
    insert_sql = """
        INSERT INTO card_stg (
            from_lang, to_lang, from_id, to_id,
            from_txt, original_txt, to_tokens, from_cefr
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """
    with open(jsonl_file, encoding='utf-8') as f:
        for idx, line in enumerate(f, start=1):
            stats.total_rows += 1
            try:
                card = json.loads(line)
            except json.JSONDecodeError as exc:
                stats.skipped_malformed += 1
                if stats.skipped_malformed <= 5:
                    logger.warning(f'Skipping row {idx}: invalid JSON ({exc})')
                continue
            if not isinstance(card, dict):
                stats.skipped_malformed += 1
                if stats.skipped_malformed <= 5:
                    logger.warning(f'Skipping row {idx}: expected a JSON object')
                continue
            from_lang = card.get('from_lang')
            to_lang = card.get('to_lang')
            if not isinstance(from_lang, str) or not isinstance(to_lang, str):
                stats.skipped_malformed += 1
                if stats.skipped_malformed <= 5:
                    logger.warning(f'Skipping row {idx}: missing from_lang or to_lang')
                continue
            missing_languages = sorted({code for code in (from_lang, to_lang) if code not in languages_ids})
            if missing_languages:
                stats.skipped_unsupported += 1
                for code in missing_languages:
                    stats.unsupported_languages[code] = stats.unsupported_languages.get(code, 0) + 1
                continue
            try:
                from_cefr = card.get('from_cefr')
                if not isinstance(from_cefr, str):
                    from_cefr = None
                pending.append(
                    (
                        languages_ids[from_lang],
                        languages_ids[to_lang],
                        card['from_id'],
                        card['to_id'],
                        card['from_txt'],
                        card['original_txt'],
                        json.dumps(card['resulting_tokens']),
                        from_cefr,
                    )
                )
            except KeyError as ke:
                stats.skipped_malformed += 1
                if stats.skipped_malformed <= 5:
                    logger.warning(f'Skipping row {idx}: missing field {ke}')
                continue
            stats.staged_rows += 1
            if len(pending) >= 2000:
                with transaction(conn):
                    conn.executemany(insert_sql, pending)
                pending = []
                if time() > last_update + 60:
                    skipped = stats.skipped_unsupported + stats.skipped_malformed
                    logger.info(f'Read {stats.total_rows} rows: {stats.staged_rows} staged, {skipped} skipped so far')
                    last_update = time()
    logger.debug('Almost done, writing the remaining entries...')
    if pending:
        with transaction(conn):
            conn.executemany(insert_sql, pending)
    if stats.unsupported_languages:
        language_details = ', '.join(
            f'{code} ({count} cards)'
            for code, count in sorted(
                stats.unsupported_languages.items(),
                key=lambda item: (-item[1], item[0]),
            )
        )
        logger.warning(
            f'Skipped {stats.skipped_unsupported} cards whose language code is not in the '
            f'supported language list: {language_details}. '
            'Add missing languages to populate_db/iso693_3.py if they should be imported.'
        )
    if stats.skipped_malformed:
        logger.warning(f'Skipped {stats.skipped_malformed} malformed rows')
    logger.info(
        f'Ingested {stats.total_rows} rows: '
        f'{stats.staged_rows} staged, '
        f'{stats.skipped_unsupported + stats.skipped_malformed} skipped'
    )
    return stats


def refresh_language_sentence_counts(conn: sqlite3.Connection) -> None:
    """Recompute distinct available sentences per language across all card pairs."""
    conn.execute('DELETE FROM language_sentence_count')
    conn.execute("""
        INSERT INTO language_sentence_count (language_id, sentence_count)
        SELECT lang_id, COUNT(*)
        FROM (
            SELECT from_lang AS lang_id, from_id AS sentence_id FROM card
            UNION
            SELECT to_lang AS lang_id, to_id AS sentence_id FROM card
        )
        GROUP BY lang_id
        """)


def merge_cards(conn: sqlite3.Connection) -> MergeStats:
    """Merge the staging table and the final one."""
    stats = MergeStats()
    with transaction(conn):
        logger.debug('Detecting cards no longer valid...')
        res = conn.execute("""
            SELECT count(1) AS to_delete
            FROM card c
                LEFT JOIN card_stg s
                    ON s.from_id = c.from_id AND s.to_id = c.to_id
            WHERE s.from_id IS NULL
            """).fetchone()
        to_delete = res['to_delete']
        if to_delete > 500:
            # around 10 cards are deleted per day, too many may be an issue with the
            # file, so better stop rather than deleting everything
            raise ValueError(f'Suspect number of cards to delete: {to_delete}')
        stats.deleted = to_delete
        if to_delete > 0:
            logger.info(f'Found {to_delete} invalid cards, deleting them')
            conn.execute("""
                DELETE FROM card
                WHERE NOT EXISTS (
                    SELECT 1 FROM card_stg s
                    WHERE s.from_id = card.from_id AND s.to_id = card.to_id
                )
                """)
        else:
            logger.info('There were no cards to delete')
        logger.info('Updating the cards which changed...')
        res = conn.execute("""
            UPDATE card
            SET
                from_txt     = s.from_txt,
                original_txt = s.original_txt,
                to_tokens    = s.to_tokens,
                from_cefr    = s.from_cefr
            FROM card_stg s
            WHERE
                card.from_id = s.from_id
            AND card.to_id = s.to_id
            AND (
                (card.from_txt, card.to_tokens) <> (s.from_txt, s.to_tokens)
                OR card.from_cefr IS NOT s.from_cefr
            )
            """)
        stats.updated = res.rowcount
        logger.info(f'Updated {stats.updated} cards')
        logger.info('Inserting new cards...')
        res = conn.execute("""
            INSERT INTO card (
                from_lang, to_lang, from_id, to_id,
                from_txt, original_txt, to_tokens, from_cefr
            )
            SELECT
                s.from_lang, s.to_lang, s.from_id, s.to_id,
                s.from_txt, s.original_txt, s.to_tokens, s.from_cefr
            FROM card_stg s
            WHERE NOT EXISTS (
                SELECT 1 FROM card c
                WHERE c.from_id = s.from_id AND c.to_id = s.to_id
            )
            """)
        stats.inserted = res.rowcount
        logger.info(f'Inserted {stats.inserted} new cards')
        refresh_language_sentence_counts(conn)
        count_row = conn.execute('SELECT COUNT(*) AS count FROM card').fetchone()
        stats.final_count = int(count_row['count'])
    return stats


def main(jsonl_file: str):
    db_path = environ.get('SQLITE_DB_PATH', 'grammar_quiz.sqlite3')
    logger.info(f'Importing cards from {jsonl_file} into {db_path}')
    conn = sqlite3.connect(db_path, isolation_level=None)
    try:
        configure_connection(conn)
        language_ids = store_language_codes(conn)
        logger.info(f'There are {len(language_ids)} supported languages')
        create_staging_table(conn)
        logger.info('Staging table ready, ingesting the cards...')
        ingest_stats = ingest_cards_file(conn, jsonl_file, language_ids)
        logger.info(f'Staging table ingested: {ingest_stats.staged_rows} cards ready to merge')
        logger.info('Merging card table')
        merge_stats = merge_cards(conn)
        delete_staging_table(conn)
        skipped = ingest_stats.skipped_unsupported + ingest_stats.skipped_malformed
        logger.info(
            f'Import summary: {ingest_stats.total_rows} rows read, '
            f'{merge_stats.inserted} cards inserted, '
            f'{merge_stats.updated} cards updated, '
            f'{merge_stats.deleted} cards deleted, '
            f'{skipped} rows skipped; '
            f'{merge_stats.final_count} cards in database'
        )
    finally:
        conn.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('cards_file', help='the JSONL file to import', type=str)
    args = parser.parse_args()
    main(args.cards_file)
