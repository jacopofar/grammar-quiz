from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def test_healthz_ok(client):
    response = client.get('/healthz')

    assert response.status_code == 200
    assert response.json() == {'status': 'ok'}


def test_healthz_reports_database_failure(client, monkeypatch):
    @asynccontextmanager
    async def broken_connection():
        raise RuntimeError('database unavailable')
        yield

    monkeypatch.setattr('backend.app.get_conn', broken_connection)

    response = client.get('/healthz')

    assert response.status_code == 503
    assert response.json() == {'status': 'error'}
