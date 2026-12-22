from authlib.integrations.starlette_client import OAuth
from fastapi import FastAPI, HTTPException
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import RedirectResponse

from backend.config import Config
from backend.dbutil import execute, fetch_one, get_conn, transaction

config = Config()


def attach_auth(app: FastAPI):
    """Attach authentication endpoints to an app.

    These endpoints allow for login, logout and session check
    """
    app.add_middleware(SessionMiddleware, secret_key=config.secret_session_key)
    oauth = OAuth()
    oauth.register(
        name='google',
        server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
        client_kwargs={
            'scope': 'openid email profile'
        },
        client_secret=config.sso_google_secret,
        client_id=config.sso_google_client_id,
    )

    @app.get("/login/googlelogin")
    async def login(request: Request):
        redirect_uri = str(request.url_for('googleauth'))
        if 'X-Forwarded-Proto' in request.headers:
            redirect_uri = redirect_uri.replace(
              'http:', request.headers['X-Forwarded-Proto'] + ':')

        # Authlib generates and stores a nonce in the session, then validates
        # it when the authorization code is exchanged for tokens.
        return await oauth.google.authorize_redirect(request, redirect_uri)

    @app.get('/login/googleauth')
    async def googleauth(request: Request):
        token = await oauth.google.authorize_access_token(request)
        user = token.get('userinfo')
        if user is None:
            user = await oauth.google.userinfo(token=token)
        if user is None:
            raise HTTPException(
                status_code=401, detail="Could not retrieve Google user info")
        async with get_conn() as conn:
            async with transaction(conn):
                found = await fetch_one(
                    conn,
                    """
                    SELECT id, mail FROM
                        account_google
                        WHERE mail = :mail
                    """,
                    {'mail': user['email']})
                if found is None:
                    id_ = await execute(
                        conn,
                        'INSERT INTO account DEFAULT VALUES')
                    await execute(
                        conn,
                        """
                            INSERT INTO account_google(id, mail)
                            VALUES (:id, :mail)
                        """,
                        {'id': id_, 'mail': user['email']})
                else:
                    id_ = found['id']

                request.session['id'] = id_
                request.session['name'] = user['given_name']
                return RedirectResponse(url='/')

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
            return dict(authenticated=False)
        return dict(
            authenticated=True,
            name=request.session['name'],
            id=request.session['id'],
          )
