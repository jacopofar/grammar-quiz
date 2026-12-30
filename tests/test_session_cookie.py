import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from backend import auth
from backend.config import Config


@pytest.fixture(autouse=True)
def _clean_cookie_settings(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv('SESSION_COOKIE_SECURE', raising=False)
    monkeypatch.delenv('SESSION_COOKIE_SAME_SITE', raising=False)


@pytest.mark.parametrize(
    'secure, same_site, expected_secure, expected_same_site',
    [
        (None, None, False, 'lax'),
        ('false', 'Strict', False, 'strict'),
        ('true', None, True, 'lax'),
        ('1', 'None', True, 'none'),
        ('0', 'lax', False, 'lax'),
    ],
)
def test_session_cookie_attributes(monkeypatch, secure, same_site, expected_secure, expected_same_site):
    if secure is not None:
        monkeypatch.setenv('SESSION_COOKIE_SECURE', secure)
    if same_site is not None:
        monkeypatch.setenv('SESSION_COOKIE_SAME_SITE', same_site)

    monkeypatch.setattr(auth, 'config', Config())
    app = FastAPI()
    auth.attach_auth(app)

    @app.get('/session')
    async def session(request: Request):
        returning = 'id' in request.session
        request.session['id'] = 42
        return returning

    scheme = 'https' if expected_secure else 'http'
    with TestClient(app, base_url=f'{scheme}://testserver') as client:
        response = client.get('/session')
        assert response.json() is False
        assert client.get('/session').json() is True
        logout = client.post('/login/logout')

    for result in (response, logout):
        flags = {part.strip().lower() for part in result.headers['set-cookie'].split(';')[1:]}
        assert 'httponly' in flags
        assert 'path=/' in flags
        assert ('secure' in flags) is expected_secure
        assert f'samesite={expected_same_site}' in flags


def test_cookie_environment_overrides_dotenv(monkeypatch, tmp_path):
    (tmp_path / '.env').write_text('SESSION_COOKIE_SECURE=true\nSESSION_COOKIE_SAME_SITE=strict\n', encoding='utf-8')
    monkeypatch.setenv('SESSION_COOKIE_SECURE', 'false')
    config = Config()
    assert config.session_cookie_secure is False
    assert config.session_cookie_same_site == 'strict'


@pytest.mark.parametrize(
    'name, value',
    [
        ('SESSION_COOKIE_SECURE', ''),
        ('SESSION_COOKIE_SECURE', 'invalid-flag'),
        ('SESSION_COOKIE_SAME_SITE', ''),
        ('SESSION_COOKIE_SAME_SITE', 'invalid-policy'),
    ],
)
def test_invalid_cookie_setting(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit) as exc_info:
        Config()

    message = str(exc_info.value)
    assert 'Invalid environment variables' in message
    assert name in message
    assert 'env.list' in message
    if value:
        assert value not in message


@pytest.mark.parametrize('secure', [None, 'false'])
def test_same_site_none_requires_secure(monkeypatch, secure):
    if secure is not None:
        monkeypatch.setenv('SESSION_COOKIE_SECURE', secure)
    monkeypatch.setenv('SESSION_COOKIE_SAME_SITE', 'none')
    with pytest.raises(SystemExit) as exc_info:
        Config()

    message = str(exc_info.value)
    assert 'SESSION_COOKIE_SAME_SITE' in message
    assert 'SESSION_COOKIE_SECURE' in message
