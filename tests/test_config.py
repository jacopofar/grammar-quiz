import pytest

from backend.config import Config


def test_missing_config_lists_environment_variables(monkeypatch):
    for name in (
        'SSO_GOOGLE_CLIENT_ID',
        'SSO_GOOGLE_SECRET',
        'SECRET_SESSION_KEY',
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(SystemExit) as exc_info:
        Config()

    message = str(exc_info.value)
    assert 'Missing required environment variables' in message
    assert 'SSO_GOOGLE_CLIENT_ID' in message
    assert 'SSO_GOOGLE_SECRET' in message
    assert 'SECRET_SESSION_KEY' in message
    assert 'env.list' in message
