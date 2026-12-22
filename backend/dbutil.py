from contextlib import asynccontextmanager
from functools import lru_cache
from importlib import resources
import logging

import asyncpg
from fastapi import FastAPI

import backend.sql
from backend.config import Config

config = Config()

__db_pool: asyncpg.pool.Pool = None

logger = logging.getLogger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global __db_pool
    logger.debug('App did startup, creating connection pool')
    __db_pool = await asyncpg.create_pool(
        dsn=str(config.pg_conn_str),
        command_timeout=10,
        )
    try:
        yield
    finally:
        logger.debug('App shutting down, terminating connection pool')
        await __db_pool.close()


@asynccontextmanager
async def get_conn():
    async with __db_pool.acquire() as conn:
        yield conn


@lru_cache()
def get_sql(query_name: str) -> str:
    """Read the content of a stored query as a string.

    SQL comments are stripped.
    """
    query = resources.files(backend.sql).joinpath(
        f'{query_name}.sql').read_text(encoding='utf-8').split('\n')
    query = [line for line in query if not line.startswith('--')]
    return '\n'.join(query)
