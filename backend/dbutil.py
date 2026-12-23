import asyncio
import logging
import sqlite3
from contextlib import asynccontextmanager
from functools import lru_cache
from importlib import resources

import aiosqlite
from fastapi import FastAPI

import backend.sql
from backend.config import get_config
from backend.migrations import apply_migrations

config = get_config()

logger = logging.getLogger(__name__)

# journal_mode=WAL is persistent in the database file and is enabled once during
# migrations; every connection still needs these per-connection safety pragmas.
PER_CONNECTION_PRAGMAS = (
    'PRAGMA busy_timeout=5000',
    'PRAGMA foreign_keys=ON',
    'PRAGMA synchronous=NORMAL',
)


async def _open_connection() -> aiosqlite.Connection:
    conn = await aiosqlite.connect(
        str(config.sqlite_db_path),
        timeout=5.0,
        isolation_level=None,
    )
    conn.row_factory = sqlite3.Row
    for pragma in PER_CONNECTION_PRAGMAS:
        cursor = await conn.execute(pragma)
        await cursor.close()
    return conn


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        'App did startup, migrating sqlite database %s',
        config.sqlite_db_path,
    )
    version = await asyncio.to_thread(apply_migrations, config.sqlite_db_path)
    logger.info('Database is at schema version %s', version)
    conn = await _open_connection()
    await conn.close()
    yield
    logger.info('App shutting down')


@asynccontextmanager
async def get_conn():
    conn = await _open_connection()
    try:
        yield conn
    finally:
        await conn.close()


@asynccontextmanager
async def transaction(conn: aiosqlite.Connection):
    """Start a short write transaction, acquiring the write lock immediately."""
    cursor = await conn.execute('BEGIN IMMEDIATE')
    await cursor.close()
    try:
        yield conn
    except BaseException:
        cursor = await conn.execute('ROLLBACK')
        await cursor.close()
        raise
    else:
        cursor = await conn.execute('COMMIT')
        await cursor.close()


async def fetch_all(conn: aiosqlite.Connection, query: str, params=None):
    cursor = await conn.execute(query, params or {})
    try:
        rows = await cursor.fetchall()
    finally:
        await cursor.close()
    return [dict(row) for row in rows]


async def fetch_one(conn: aiosqlite.Connection, query: str, params=None):
    cursor = await conn.execute(query, params or {})
    try:
        row = await cursor.fetchone()
    finally:
        await cursor.close()
    return dict(row) if row is not None else None


async def execute(conn: aiosqlite.Connection, query: str, params=None):
    cursor = await conn.execute(query, params or {})
    try:
        return cursor.lastrowid
    finally:
        await cursor.close()


@lru_cache
def get_sql(query_name: str) -> str:
    """Read the content of a stored query as a string.

    SQL comments are stripped.
    """
    query = resources.files(backend.sql).joinpath(f'{query_name}.sql').read_text(encoding='utf-8').split('\n')
    query = [line for line in query if not line.startswith('--')]
    return '\n'.join(query)
