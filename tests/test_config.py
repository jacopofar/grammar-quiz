import logging
from pathlib import Path

import pytest

from backend.config import Config


def test_missing_session_secret_is_fatal(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv('SECRET_SESSION_KEY', raising=False)

    with pytest.raises(SystemExit) as exc_info:
        Config()

    message = str(exc_info.value)
    assert 'Missing required environment variables' in message
    assert 'SECRET_SESSION_KEY' in message
    assert 'SSO_GOOGLE_CLIENT_ID' not in message
    assert 'env.list' in message


def test_missing_sso_credentials_are_optional(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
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


def test_rate_limit_defaults_and_environment_configuration(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('SECRET_SESSION_KEY', 'env-secret')
    for name in (
        'LOGIN_RATE_LIMIT_ATTEMPTS',
        'LOGIN_RATE_LIMIT_WINDOW_SECONDS',
        'REGISTRATION_RATE_LIMIT_ATTEMPTS',
        'REGISTRATION_RATE_LIMIT_WINDOW_SECONDS',
    ):
        monkeypatch.delenv(name, raising=False)

    config = Config()
    assert config.login_rate_limit_attempts == 10
    assert config.login_rate_limit_window_seconds == 900
    assert config.registration_rate_limit_attempts == 10
    assert config.registration_rate_limit_window_seconds == 3600

    monkeypatch.setenv('LOGIN_RATE_LIMIT_ATTEMPTS', '3')
    monkeypatch.setenv('REGISTRATION_RATE_LIMIT_WINDOW_SECONDS', '120')
    configured = Config()
    assert configured.login_rate_limit_attempts == 3
    assert configured.registration_rate_limit_window_seconds == 120


def test_dotenv_loads_values_and_logs_sources(monkeypatch, tmp_path, caplog):
    monkeypatch.chdir(tmp_path)
    for name in (
        'SQLITE_DB_PATH',
        'SSO_GOOGLE_CLIENT_ID',
        'SSO_GOOGLE_SECRET',
        'SSO_DISCORD_CLIENT_ID',
        'SSO_DISCORD_SECRET',
        'SECRET_SESSION_KEY',
    ):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / '.env').write_text(
        """SQLITE_DB_PATH=from-dotenv.sqlite3
SECRET_SESSION_KEY=dotenv-secret
SSO_GOOGLE_CLIENT_ID=dotenv-client
""",
        encoding='utf-8',
    )

    caplog.set_level(logging.INFO)
    config = Config()

    assert config.sqlite_db_path == Path('from-dotenv.sqlite3')
    assert config.secret_session_key == 'dotenv-secret'
    assert config.sso_google_client_id == 'dotenv-client'
    assert config.sources['SQLITE_DB_PATH'] == '.env file (.env)'
    assert config.sources['SSO_GOOGLE_CLIENT_ID'] == '.env file (.env)'
    assert config.sources['SSO_GOOGLE_SECRET'] == 'default value'
    assert 'Found .env file: .env' in caplog.text
    assert 'SQLITE_DB_PATH loaded from .env file (.env)' in caplog.text
    assert 'SSO_GOOGLE_SECRET loaded from default value' in caplog.text


def test_logs_when_env_file_is_missing(monkeypatch, tmp_path, caplog):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('SECRET_SESSION_KEY', 'env-secret')

    caplog.set_level(logging.INFO)
    Config()

    assert 'No .env file found (looked for: .env)' in caplog.text


def test_logs_env_file_presence_even_when_no_values_come_from_it(monkeypatch, tmp_path, caplog):
    monkeypatch.chdir(tmp_path)
    (tmp_path / '.env').write_text('UNRELATED=value\n', encoding='utf-8')
    monkeypatch.setenv('SECRET_SESSION_KEY', 'env-secret')

    caplog.set_level(logging.INFO)
    config = Config()

    assert config.sources['SECRET_SESSION_KEY'] == 'environment variable'
    assert 'Found .env file: .env' in caplog.text
    assert 'SECRET_SESSION_KEY loaded from environment variable' in caplog.text


def test_environment_variables_take_precedence_over_dotenv(monkeypatch, tmp_path, caplog):
    monkeypatch.chdir(tmp_path)
    for name in (
        'SQLITE_DB_PATH',
        'SSO_GOOGLE_CLIENT_ID',
        'SSO_GOOGLE_SECRET',
        'SSO_DISCORD_CLIENT_ID',
        'SSO_DISCORD_SECRET',
        'SECRET_SESSION_KEY',
    ):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / '.env').write_text(
        """SQLITE_DB_PATH=from-dotenv.sqlite3
SECRET_SESSION_KEY=dotenv-secret
SSO_GOOGLE_CLIENT_ID=dotenv-client
""",
        encoding='utf-8',
    )
    monkeypatch.setenv('SQLITE_DB_PATH', 'from-env.sqlite3')
    monkeypatch.setenv('SECRET_SESSION_KEY', 'env-secret')

    caplog.set_level(logging.INFO)
    config = Config()

    assert config.sqlite_db_path == Path('from-env.sqlite3')
    assert config.secret_session_key == 'env-secret'
    assert config.sso_google_client_id == 'dotenv-client'
    assert config.sources['SQLITE_DB_PATH'] == 'environment variable'
    assert config.sources['SECRET_SESSION_KEY'] == 'environment variable'
    assert config.sources['SSO_GOOGLE_CLIENT_ID'] == '.env file (.env)'
    assert 'Found .env file: .env' in caplog.text
    assert 'SQLITE_DB_PATH loaded from environment variable' in caplog.text
    assert 'SSO_GOOGLE_CLIENT_ID loaded from .env file (.env)' in caplog.text
