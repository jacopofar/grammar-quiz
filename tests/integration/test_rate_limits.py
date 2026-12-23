import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.config import get_config
from backend.rate_limit import rate_limiter


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def _configure_limits(monkeypatch, **values):
    config = get_config()
    for name, value in values.items():
        monkeypatch.setattr(config, name, value)


def test_failed_logins_are_throttled_until_window_expires(client, monkeypatch):
    _configure_limits(
        monkeypatch,
        login_rate_limit_attempts=2,
        login_rate_limit_window_seconds=60,
    )
    now = 1000.0
    monkeypatch.setattr(rate_limiter, '_clock', lambda: now)

    response = client.post(
        '/register_user',
        json={'username': 'ratelimitlogin', 'password': 'rightpassword'},
    )
    assert response.status_code == 200

    for _ in range(2):
        response = client.post(
            '/login',
            json={'username': 'ratelimitlogin', 'password': 'wrongpassword'},
        )
        assert response.status_code == 400
        assert response.json() == {'error': 'Invalid credentials'}

    response = client.post(
        '/login',
        json={'username': 'ratelimitlogin', 'password': 'rightpassword'},
    )
    assert response.status_code == 429
    assert 'Too many failed login attempts' in response.json()['error']
    assert int(response.headers['Retry-After']) >= 1

    now += 61
    response = client.post(
        '/login',
        json={'username': 'ratelimitlogin', 'password': 'rightpassword'},
    )
    assert response.status_code == 200


def test_successful_login_is_not_throttled_below_failure_limit(client, monkeypatch):
    _configure_limits(
        monkeypatch,
        login_rate_limit_attempts=2,
        login_rate_limit_window_seconds=60,
    )

    response = client.post(
        '/register_user',
        json={'username': 'normallogin', 'password': 'rightpassword'},
    )
    assert response.status_code == 200
    response = client.post(
        '/login',
        json={'username': 'normallogin', 'password': 'rightpassword'},
    )
    assert response.status_code == 200
    assert response.json() == 'OK'


def test_registration_attempts_are_throttled_until_window_expires(client, monkeypatch):
    _configure_limits(
        monkeypatch,
        registration_rate_limit_attempts=2,
        registration_rate_limit_window_seconds=60,
    )
    now = 2000.0
    monkeypatch.setattr(rate_limiter, '_clock', lambda: now)

    for username in ('ratelimituser1', 'ratelimituser2'):
        response = client.post(
            '/register_user',
            json={'username': username, 'password': 'password'},
        )
        assert response.status_code == 200

    response = client.post(
        '/register_user',
        json={'username': 'ratelimituser3', 'password': 'password'},
    )
    assert response.status_code == 429
    assert 'Too many registration attempts' in response.json()['error']
    assert int(response.headers['Retry-After']) >= 1

    now += 61
    response = client.post(
        '/register_user',
        json={'username': 'ratelimituser3', 'password': 'password'},
    )
    assert response.status_code == 200
