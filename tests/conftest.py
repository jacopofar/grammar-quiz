import os
import sqlite3
import tempfile
from pathlib import Path

import pytest

from backend.migrations import apply_migrations
from backend.rate_limit import rate_limiter

ROOT = Path(__file__).resolve().parent.parent

_tmpdir = tempfile.TemporaryDirectory()
_db_path = Path(_tmpdir.name) / 'test.sqlite3'

apply_migrations(_db_path)
conn = sqlite3.connect(_db_path)
conn.execute('PRAGMA foreign_keys=ON')
conn.executescript((ROOT / 'tests/database_content.sql').read_text(encoding='utf-8'))
conn.commit()
conn.close()

os.environ['SQLITE_DB_PATH'] = str(_db_path)
os.environ.setdefault('SSO_GOOGLE_CLIENT_ID', 'fake')
os.environ.setdefault('SSO_GOOGLE_SECRET', 'fake')
os.environ.setdefault('SSO_DISCORD_CLIENT_ID', 'fake')
os.environ.setdefault('SSO_DISCORD_SECRET', 'fake')
os.environ.setdefault('SECRET_SESSION_KEY', 'fake')


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    rate_limiter.clear()
    yield
    rate_limiter.clear()
