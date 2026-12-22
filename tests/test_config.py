import pytest

from backend.config import Config


def test_missing_session_secret_is_fatal(monkeypatch):
    monkeypatch.delenv('SECRET_SESSION_KEY', raising=False)

    with pytest.raises(SystemExit) as exc_info:
        Config()

    message = str(exc_info.value)
    assert 'Missing required environment variables' in message
    assert 'SECRET_SESSION_KEY' in message
    assert 'SSO_GOOGLE_CLIENT_ID' not in message
    assert 'env.list' in message


def test_missing_sso_credentials_are_optional(monkeypatch):
    for name in (
        'SSO_GOOGLE_CLIENT_ID',
        'SSO_GOOGLE_SECRET',
        'SSO_DISCORD_CLIENT_ID',
        'SSO_DISCORD_SECRET',
    ):
        monkeypatch.delenv(name, raising=False)

    config = Config()

    assert config.sso_google_client_id is None
    assert config.sso_google_secret is None
    assert config.sso_discord_client_id is None
    assert config.sso_discord_secret is None
