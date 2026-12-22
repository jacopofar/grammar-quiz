import os
import sqlite3
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def _db_row(username: str) -> tuple[str, str]:
    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    try:
        return conn.execute(
            """
            SELECT password_hash, password_salt
            FROM account_internal
            WHERE username = ?
            """,
            (username,),
        ).fetchone()
    finally:
        conn.close()


def test_new_registration_uses_argon2id(client):
    response = client.post(
        '/register_user',
        json={
            'username': 'argon2user',
            'password': 'correct horse battery staple',
        },
    )

    assert response.status_code == 200
    password_hash, password_salt = _db_row('argon2user')
    assert password_hash.startswith('$argon2id$')
    assert password_salt == ''


def test_legacy_sha256_login_rehashes_password(client):
    username = 'legacyuser'
    password = 'legacy password'
    salt = 'legacysalt'
    legacy_hash = sha256((password + salt).encode('utf-8')).hexdigest()
    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    try:
        conn.execute('PRAGMA foreign_keys=ON')
        cursor = conn.execute('INSERT INTO account DEFAULT VALUES')
        account_id = cursor.lastrowid
        conn.execute(
            """
            INSERT INTO account_internal(
                id, username, password_hash, password_salt)
            VALUES (?, ?, ?, ?)
            """,
            (account_id, username, legacy_hash, salt),
        )
        conn.commit()
    finally:
        conn.close()

    response = client.post(
        '/login',
        json={'username': username, 'password': password},
    )

    assert response.status_code == 200
    assert response.json() == 'OK'
    password_hash, password_salt = _db_row(username)
    assert password_hash.startswith('$argon2id$')
    assert password_salt == ''

    # The upgraded hash works for subsequent logins.
    response = client.post(
        '/login',
        json={'username': username, 'password': password},
    )
    assert response.status_code == 200
    assert response.json() == 'OK'

    # Wrong passwords still fail with the same generic error.
    response = client.post(
        '/login',
        json={'username': username, 'password': 'wrong password'},
    )
    assert response.status_code == 400
    assert response.json() == {'error': 'Invalid credentials'}
