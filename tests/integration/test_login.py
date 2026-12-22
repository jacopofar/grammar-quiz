import pytest
from fastapi.testclient import TestClient

from backend.app import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def test_sso_providers(client):
    response = client.get('/login/providers')
    assert response.status_code == 200
    assert response.json() == {'google': True, 'discord': True}


def test_wrong_login(client):
    response = client.post(
        '/login',
        json={
            'username': 'john',
            'password': 'fakepassword',
        },
    )
    assert response.status_code == 400
    assert response.json()['error'] == 'Invalid credentials'


def test_create_user(client):
    response = client.post(
        '/register_user',
        json={
            'username': 'realuser',
            'password': 'rightpassword',
        },
    )
    assert response.status_code == 200

    response = client.post(
        '/register_user',
        json={
            'username': 'realuser',
            'password': 'rightpassword',
        },
    )
    assert response.status_code == 409

    response = client.post(
        '/login',
        json={
            'username': 'realuser',
            'password': 'wrongpassword',
        },
    )
    assert response.status_code == 400

    response = client.post(
        '/login',
        json={
            'username': 'realuser',
            'password': 'rightpassword',
        },
    )
    assert response.status_code == 200
    response = client.get(
        '/login/whoami',
    )
    assert response.status_code == 200
    identity = response.json()
    assert identity['authenticated'] is True
    assert identity['name'] == 'realuser'
    assert identity['has_password'] is True
    assert isinstance(identity['id'], int)
    assert identity['id'] > 1
