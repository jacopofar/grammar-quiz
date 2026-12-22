import os
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_tmpdir = tempfile.TemporaryDirectory()
_db_path = Path(_tmpdir.name) / 'test.sqlite3'

conn = sqlite3.connect(_db_path)
conn.execute('PRAGMA foreign_keys=ON')
conn.executescript(
    (ROOT / 'scripts/populate_db/schema.sql').read_text(encoding='utf-8'))
conn.executescript(
    (ROOT / 'tests/database_content.sql').read_text(encoding='utf-8'))
conn.commit()
conn.close()

os.environ['SQLITE_DB_PATH'] = str(_db_path)
os.environ.setdefault('SSO_GOOGLE_CLIENT_ID', 'fake')
os.environ.setdefault('SSO_GOOGLE_SECRET', 'fake')
os.environ.setdefault('SSO_DISCORD_CLIENT_ID', 'fake')
os.environ.setdefault('SSO_DISCORD_SECRET', 'fake')
os.environ.setdefault('SECRET_SESSION_KEY', 'fake')
