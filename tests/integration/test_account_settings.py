import os
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def _query(sql, params=()):
    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def test_change_password_clears_session_and_invalidates_old_password(client):
    username = 'pwdchangeuser'
    response = client.post(
        '/register_user',
        json={'username': username, 'password': 'oldpassword'},
    )
    assert response.status_code == 200
    assert client.get('/login/whoami').json()['has_password'] is True

    response = client.post(
        '/account/password',
        json={'current_password': 'wrongpassword', 'new_password': 'newpassword'},
    )
    assert response.status_code == 400
    assert response.json() == {'error': 'Invalid current password'}

    response = client.post(
        '/account/password',
        json={'current_password': 'oldpassword', 'new_password': 'newpassword'},
    )
    assert response.status_code == 200
    assert response.json() == 'OK'
    assert client.get('/login/whoami').json() == {'authenticated': False}

    response = client.post(
        '/login',
        json={'username': username, 'password': 'oldpassword'},
    )
    assert response.status_code == 400

    response = client.post(
        '/login',
        json={'username': username, 'password': 'newpassword'},
    )
    assert response.status_code == 200
    assert response.json() == 'OK'


def test_delete_account_requires_username_and_removes_owned_data(client):
    username = 'deleteuser'
    response = client.post(
        '/register_user',
        json={'username': username, 'password': 'deletepassword'},
    )
    assert response.status_code == 200
    account_id = client.get('/login/whoami').json()['id']

    cards = client.post(
        '/draw_cards',
        json={'target_lang': 'deu', 'source_langs': ['eng', 'jap']},
    ).json()
    assert len(cards) >= 2
    card1, card2 = cards[0], cards[1]
    assert (
        client.post(
            '/register_answer',
            json={
                'from_id': card1['from_id'],
                'to_id': card1['to_id'],
                'expected_answers': ['answer'],
                'given_answers': ['answer'],
                'correct': True,
                'repetition': False,
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            '/take_note',
            json={
                'from_id': card1['from_id'],
                'to_id': card1['to_id'],
                'hint': 'hint',
                'explanation': 'explanation',
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            '/report_issue',
            json={
                'from_id': card2['from_id'],
                'to_id': card2['to_id'],
                'issue_type': 'OTHER',
                'description': 'reported',
            },
        ).status_code
        == 200
    )

    owned_tables = (
        'card_user_state',
        'revlog',
        'card_trouble',
        'card_note',
        'latest_language',
    )
    for table in owned_tables:
        count = _query(f'SELECT COUNT(*) FROM {table} WHERE account_id = ?', (account_id,))[0][0]
        assert count > 0, table
    card_count = _query('SELECT COUNT(*) FROM card')[0][0]
    language_count = _query('SELECT COUNT(*) FROM language')[0][0]

    response = client.post('/account/delete', json={'confirm_username': 'wrong'})
    assert response.status_code == 400
    assert _query('SELECT COUNT(*) FROM account WHERE id = ?', (account_id,))[0][0] == 1

    response = client.post('/account/delete', json={'confirm_username': username})
    assert response.status_code == 200
    assert response.json() == 'OK'
    assert client.get('/login/whoami').json() == {'authenticated': False}

    for table in owned_tables:
        assert _query(f'SELECT COUNT(*) FROM {table} WHERE account_id = ?', (account_id,))[0][0] == 0
    assert _query('SELECT COUNT(*) FROM account WHERE id = ?', (account_id,))[0][0] == 0
    assert _query('SELECT COUNT(*) FROM account_internal WHERE id = ?', (account_id,))[0][0] == 0
    assert _query('SELECT COUNT(*) FROM card')[0][0] == card_count
    assert _query('SELECT COUNT(*) FROM language')[0][0] == language_count

    response = client.post(
        '/login',
        json={'username': username, 'password': 'deletepassword'},
    )
    assert response.status_code == 400
