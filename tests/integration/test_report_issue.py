import os
import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def test_report_issue_accepts_and_stores_other(client):
    response = client.post(
        '/report_issue',
        json={
            'from_id': 1,
            'to_id': 2,
            'issue_type': 'OTHER',
            'description': 'Something else is wrong',
        },
    )

    assert response.status_code == 200
    assert response.json() == 'OK'

    conn = sqlite3.connect(os.environ['SQLITE_DB_PATH'])
    try:
        row = conn.execute(
            """
            SELECT issue_type, description
            FROM card_trouble
            WHERE from_id = 1 AND to_id = 2 AND account_id = 1
            """
        ).fetchone()
    finally:
        conn.close()

    assert row == ('OTHER', 'Something else is wrong')
