import logging
from urllib.parse import urlsplit

from authlib.integrations.starlette_client import OAuth
from fastapi import FastAPI, HTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import RedirectResponse

from backend.config import get_config
from backend.dbutil import execute, fetch_one, get_conn, transaction

config = get_config()
logger = logging.getLogger(__name__)

SSO_PROVIDER_LABELS = {
    'google': 'Google',
    'discord': 'Discord',
}


def _has_value(value: str | None) -> bool:
    return bool(value and value.strip())


def _provider_settings() -> dict[str, dict]:
    return {
        'google': {
            'label': 'Google',
            'missing': [
                name
                for name, value in (
                    ('SSO_GOOGLE_CLIENT_ID', config.sso_google_client_id),
                    ('SSO_GOOGLE_SECRET', config.sso_google_secret),
                )
                if not _has_value(value)
            ],
        },
        'discord': {
            'label': 'Discord',
            'missing': [
                name
                for name, value in (
                    ('SSO_DISCORD_CLIENT_ID', config.sso_discord_client_id),
                    ('SSO_DISCORD_SECRET', config.sso_discord_secret),
                )
                if not _has_value(value)
            ],
        },
    }


def log_sso_configuration(app: FastAPI) -> None:
    """Log any SSO providers that are disabled due to missing config."""
    for provider, status in app.state.sso_providers.items():
        if not status['enabled']:
            logger.warning(
                '%s SSO is disabled: missing %s',
                SSO_PROVIDER_LABELS[provider],
                ', '.join(status['missing']),
            )


def _external_origin(request: Request) -> str:
    proto = request.headers.get('X-Forwarded-Proto', request.url.scheme).split(',')[0].strip()
    host = request.headers.get('X-Forwarded-Host') or request.headers.get('Host') or request.url.netloc
    return f'{proto}://{host}'


def _app_base_path(request: Request) -> str:
    referer = request.headers.get('Referer')
    if referer:
        referer_path = urlsplit(referer).path
        if referer_path.endswith('/app'):
            referer_path += '/'
        if referer_path.endswith('/app/'):
            return referer_path
    forwarded_prefix = request.headers.get('X-Forwarded-Prefix', '').strip('/')
    if forwarded_prefix:
        return f'/{forwarded_prefix}/app/'
    return '/app/'


def _redirect_uri(request: Request, endpoint: str) -> str:
    return f'{_external_origin(request)}{_app_base_path(request)}login/{endpoint}'


async def _get_or_create_sso_account(provider: str, subject: str, email: str | None, display_name: str | None) -> int:
    """Return the account id for a provider identity, creating it if needed."""
    async with get_conn() as conn, transaction(conn):
        found = await fetch_one(
            conn,
            """
                SELECT account_id FROM account_identity
                WHERE provider = :provider AND subject = :subject
                """,
            {'provider': provider, 'subject': subject},
        )
        if found is None:
            account_id = await execute(conn, 'INSERT INTO account DEFAULT VALUES')
            await execute(
                conn,
                """
                    INSERT INTO account_identity(
                        account_id, provider, subject, email, display_name)
                    VALUES (
                        :account_id, :provider, :subject, :email, :display_name)
                    """,
                {
                    'account_id': account_id,
                    'provider': provider,
                    'subject': subject,
                    'email': email,
                    'display_name': display_name,
                },
            )
        else:
            account_id = found['account_id']
            await execute(
                conn,
                """
                    UPDATE account_identity
                    SET
                        email = COALESCE(:email, email),
                        display_name = COALESCE(:display_name, display_name)
                    WHERE provider = :provider AND subject = :subject
                    """,
                {
                    'provider': provider,
                    'subject': subject,
                    'email': email,
                    'display_name': display_name,
                },
            )
        return account_id


async def _complete_sso_login(
    request: Request, provider: str, subject: str, email: str | None, display_name: str
) -> None:
    account_id = await _get_or_create_sso_account(provider, subject, email, display_name)
    request.session['id'] = account_id
    request.session['name'] = display_name


def attach_auth(app: FastAPI):
    """Attach authentication endpoints to an app.

    These endpoints allow for login, logout and session check
    """
    app.add_middleware(
        SessionMiddleware,
        secret_key=config.secret_session_key,
        https_only=config.session_cookie_secure,
        same_site=config.session_cookie_same_site,
    )
    provider_settings = _provider_settings()
    app.state.sso_providers = {
        provider: {
            'enabled': not settings['missing'],
            'missing': settings['missing'],
        }
        for provider, settings in provider_settings.items()
    }

    oauth = OAuth()
    if app.state.sso_providers['google']['enabled']:
        oauth.register(
            name='google',
            server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
            client_kwargs={'scope': 'openid email profile'},
            client_secret=config.sso_google_secret,
            client_id=config.sso_google_client_id,
        )
    if app.state.sso_providers['discord']['enabled']:
        oauth.register(
            name='discord',
            client_id=config.sso_discord_client_id,
            client_secret=config.sso_discord_secret,
            authorize_url='https://discord.com/oauth2/authorize',
            access_token_url='https://discord.com/api/oauth2/token',
            api_base_url='https://discord.com/api/',
            client_kwargs={
                'scope': 'identify email',
                'token_endpoint_auth_method': 'client_secret_post',
            },
        )

    @app.get('/login/providers')
    async def sso_providers():
        return {provider: status['enabled'] for provider, status in app.state.sso_providers.items()}

    @app.get('/login/googlelogin')
    @app.get('/app/login/googlelogin', include_in_schema=False)
    async def login(request: Request):
        if not app.state.sso_providers['google']['enabled']:
            raise HTTPException(status_code=503, detail='Google login is not configured')
        return await oauth.google.authorize_redirect(request, _redirect_uri(request, 'googleauth'))

    @app.get('/login/googleauth')
    @app.get('/app/login/googleauth', include_in_schema=False)
    async def googleauth(request: Request):
        if not app.state.sso_providers['google']['enabled']:
            raise HTTPException(status_code=503, detail='Google login is not configured')
        token = await oauth.google.authorize_access_token(request)
        user = token.get('userinfo')
        if user is None:
            user = await oauth.google.userinfo(token=token)
        if user is None or not user.get('sub'):
            raise HTTPException(status_code=401, detail='Could not retrieve Google user info')
        email = user.get('email')
        display_name = user.get('given_name') or user.get('name') or email or 'Google user'
        await _complete_sso_login(request, 'google', str(user['sub']), email, display_name)
        return RedirectResponse(url='../')

    @app.get('/login/discordlogin')
    @app.get('/app/login/discordlogin', include_in_schema=False)
    async def discord_login(request: Request):
        if not app.state.sso_providers['discord']['enabled']:
            raise HTTPException(status_code=503, detail='Discord login is not configured')
        return await oauth.discord.authorize_redirect(request, _redirect_uri(request, 'discordauth'))

    @app.get('/login/discordauth')
    @app.get('/app/login/discordauth', include_in_schema=False)
    async def discordauth(request: Request):
        if not app.state.sso_providers['discord']['enabled']:
            raise HTTPException(status_code=503, detail='Discord login is not configured')
        token = await oauth.discord.authorize_access_token(request)
        response = await oauth.discord.get('users/@me', token=token)
        response.raise_for_status()
        profile = response.json()
        subject = profile.get('id')
        if not subject:
            raise HTTPException(status_code=401, detail='Could not retrieve Discord user info')
        display_name = profile.get('global_name') or profile.get('username') or 'Discord user'
        await _complete_sso_login(request, 'discord', str(subject), profile.get('email'), display_name)
        return RedirectResponse(url='../')

    @app.post('/login/logout')
    async def logout(request: Request):
        if 'name' in request.session:
            del request.session['name']
        if 'id' in request.session:
            del request.session['id']
        return 'Logged out'

    @app.get('/login/whoami')
    async def whoami(request: Request):
        if 'name' not in request.session:
            return {'authenticated': False}
        async with get_conn() as conn:
            internal = await fetch_one(
                conn,
                'SELECT 1 FROM account_internal WHERE id = :id',
                {'id': request.session['id']},
            )
        return {
            'authenticated': True,
            'name': request.session['name'],
            'id': request.session['id'],
            'has_password': internal is not None,
        }
