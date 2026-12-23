import asyncio
import io
import json
import logging
import zipfile
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from fastapi import FastAPI, status
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response

from backend.auth import attach_auth, log_sso_configuration
from backend.config import get_config
from backend.dbutil import (
    execute,
    fetch_all,
    fetch_one,
    get_conn,
    get_sql,
    transaction,
)
from backend.dbutil import lifespan as db_lifespan
from backend.passwords import hash_password, verify_password
from backend.rate_limit import rate_limiter

config = get_config()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s: %(message)s',
)
logger = logging.getLogger(__name__)

# Maximum number of new cards and due/expired cards returned by a study draw.
STUDY_BATCH_SIZE = 20

EXPORT_README = """# Grammar Quiz review export

This archive contains `revision_logs.jsonl`, with one JSON object per review
you submitted in Grammar Quiz.

Each record includes:

- `from_id` / `to_id`: Tatoeba sentence IDs for the source and target sentences
- `review_time`: timestamp of the review
- `answers`: answers you gave
- `expected_answers`: expected answers
- `correct`: whether the review was correct
- `from_txt`: source sentence text
- `to_tokens`: target sentence tokens

## Sentence data attribution and license

Sentence text and translations come from Tatoeba (https://tatoeba.org/) and
are contributed by its volunteers. Tatoeba's textual sentence data is made
available primarily under the Creative Commons Attribution 2.0 France license
(CC BY 2.0 FR, https://creativecommons.org/licenses/by/2.0/fr/). See Tatoeba's
Terms of Use (https://tatoeba.org/en/terms_of_use#section-6) for license details
and attribution requirements. Please credit Tatoeba and its contributors when
reusing sentence data.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    log_sso_configuration(app)
    async with db_lifespan(app):
        yield


app = FastAPI(lifespan=lifespan)

attach_auth(app)


def decode_json_field(row, field):
    if row is not None and isinstance(row.get(field), str):
        row[field] = json.loads(row[field])
    return row


def _client_key(request: Request) -> str:
    if request.client is None:
        return 'unknown'
    return request.client.host


def _rate_limited(error: str, retry_after: int) -> JSONResponse:
    return JSONResponse(
        {'error': error},
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={'Retry-After': str(retry_after)},
    )


# TODO later use a reverse proxy to serve static files
# this works perfectly for now
app.mount('/app', StaticFiles(directory=Path(__file__).parent / 'static', check_dir=False, html=True), name='app_files')


@app.get('/')
def index():
    """Redirect the user to the static app."""
    return RedirectResponse(url='app/')


@app.get('/healthz')
async def healthz():
    """Report whether the database is reachable and the schema is usable."""
    try:
        async with get_conn() as conn:
            await fetch_one(conn, 'SELECT 1 FROM language LIMIT 1')
    except Exception:  # noqa: BLE001 - any database failure means unhealthy
        return JSONResponse(
            {'status': 'error'},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return {'status': 'ok'}


@app.get('/languages')
async def get_languages(request: Request):
    """Return list of all available languages and latest used ones."""
    current_user = request.session.get('id', 1)

    async with get_conn() as conn:
        langs = await fetch_all(
            conn,
            """
            SELECT
                l.iso693_3,
                l.name,
                COALESCE(lsc.sentence_count, 0) AS sentence_count
            FROM language l
                LEFT JOIN language_sentence_count lsc
                    ON lsc.language_id = l.id
            """,
        )
        latest = await fetch_one(
            conn,
            """
            SELECT
                src_langs, tgt_lang
            FROM latest_language
                WHERE account_id = :account_id
            """,
            {'account_id': current_user},
        )
        if latest is None:
            return {'languages': langs}
        else:
            decode_json_field(latest, 'src_langs')
            return {'languages': langs, 'selected': latest}


class QuizRequest(BaseModel):
    source_langs: list[str]
    target_lang: str
    cefr_levels: list[str] = Field(default_factory=list)


@app.post('/draw_cards')
async def draw_cards(qr: QuizRequest, request: Request):
    """Return the cards to test for this session.

    The selection contains both old cards to renew and a given number of
    brand new cards.
    """
    started = perf_counter()
    current_user = request.session.get('id', 1)
    cefr_levels = qr.cefr_levels if 'eng' in qr.source_langs else []
    target_lang = qr.target_lang
    source_langs = ','.join(qr.source_langs) or '(none)'
    cefr_filter = ','.join(cefr_levels) or 'all'
    logger.info(
        'draw_cards requested: target=%s sources=%s cefr_levels=%s user=%s',
        target_lang,
        source_langs,
        cefr_filter,
        current_user,
    )
    params = {
        'target_lang': qr.target_lang,
        'source_langs': json.dumps(qr.source_langs),
        'account_id': current_user,
        'limit': STUDY_BATCH_SIZE,
        'cefr_levels': json.dumps(cefr_levels),
        'filter_cefr': int(bool(cefr_levels)),
    }

    async with get_conn() as conn:
        if current_user == 1:
            cards_new = await fetch_all(conn, get_sql('draw_new_cards'), params)
            for card in cards_new:
                decode_json_field(card, 'to_tokens')
            logger.info(
                'draw_cards retrieved: target=%s sources=%s cefr_levels=%s new=%d due=0 total=%d duration=%.3fs',
                target_lang,
                source_langs,
                cefr_filter,
                len(cards_new),
                len(cards_new),
                perf_counter() - started,
            )
            return cards_new

        async with transaction(conn):
            cards_new = await fetch_all(conn, get_sql('draw_new_cards'), params)
            for card in cards_new:
                decode_json_field(card, 'to_tokens')

            # store the selected language so next time the menu can show it directly
            await execute(
                conn, 'DELETE FROM latest_language WHERE account_id = :account_id', {'account_id': current_user}
            )
            await execute(
                conn,
                """
                INSERT INTO latest_language(
                    account_id, src_langs, tgt_lang
                    ) VALUES (:account_id, :src_langs, :tgt_lang)""",
                {
                    'account_id': current_user,
                    'src_langs': json.dumps(qr.source_langs),
                    'tgt_lang': qr.target_lang,
                },
            )
            expired_cards = await fetch_all(conn, get_sql('get_expired_cards'), params)
            for ec in expired_cards:
                decode_json_field(ec, 'to_tokens')
            result = expired_cards + cards_new
            logger.info(
                'draw_cards retrieved: target=%s sources=%s cefr_levels=%s new=%d due=%d total=%d duration=%.3fs',
                target_lang,
                source_langs,
                cefr_filter,
                len(cards_new),
                len(expired_cards),
                len(result),
                perf_counter() - started,
            )
            return result


class CardAnswer(BaseModel):
    from_id: int
    to_id: int
    expected_answers: list[str]
    given_answers: list[str]
    correct: bool
    repetition: bool


@app.post('/register_answer')
async def register_answer(ans: CardAnswer, request: Request):
    """Register the answer an user gave to a card.

    This is used both to decide whether and when to show the card again and
    to collect information about which words and sentences are hard and which
    mistakes are the most common.
    """
    current_user = request.session.get('id', 1)
    async with get_conn() as conn, transaction(conn):
        await execute(
            conn,
            get_sql('insert_revlog'),
            {
                'from_id': ans.from_id,
                'to_id': ans.to_id,
                'account_id': current_user,
                'review_time': datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S.%f'),
                'answers': json.dumps(ans.given_answers),
                'expected_answers': json.dumps(ans.expected_answers),
                'correct': int(ans.correct),
            },
        )
        # user 1 is the anonymous user, so there's no revision time update
        if current_user == 1:
            return 'OK'
        # repetitions in the same session do not affect further the state
        if not ans.repetition:
            if ans.correct:
                # correct, roughly equivalent to "Easy" in Anki
                # EF = EF + 0.15
                #  if new, EF is 2.5 + 0.15 = 2.65
                # I = 1 iif new card
                # I = 6 iif I = 1
                # I = round(I * EF) iif I > 1 and not new card
                # next review in I days
                query = get_sql('reschedule_correct_card')
            else:
                # not correct, roughly equivalent to "Again" in Anki
                # EF = max(1.3, EF - 0.2)
                #  if new, EF is assumed 2.5, so will become 2.5 - 0.2 = 2.3
                # I = 1
                query = get_sql('reschedule_wrong_card')
            await execute(
                conn,
                query,
                {
                    'from_id': ans.from_id,
                    'to_id': ans.to_id,
                    'account_id': current_user,
                },
            )
        return 'OK'


class IssueReport(BaseModel):
    description: str
    from_id: int
    to_id: int
    issue_type: str


@app.post('/report_issue')
async def report_issue(issue: IssueReport, request: Request):
    current_user = request.session.get('id', 1)
    async with get_conn() as conn, transaction(conn):
        await execute(
            conn,
            """
                INSERT INTO card_trouble (
                    from_id, to_id, account_id, ts, description, issue_type)
                VALUES
                    (
                        :from_id,
                        :to_id,
                        :account_id,
                        CURRENT_TIMESTAMP,
                        :description,
                        :issue_type
                    )
                """,
            {
                'from_id': issue.from_id,
                'to_id': issue.to_id,
                'account_id': current_user,
                'description': issue.description,
                'issue_type': issue.issue_type,
            },
        )
        if current_user != 1:
            await execute(
                conn,
                """
                    DELETE FROM card_user_state
                    WHERE
                        from_id = :from_id
                        AND to_id = :to_id
                        AND account_id = :account_id
                    """,
                {
                    'from_id': issue.from_id,
                    'to_id': issue.to_id,
                    'account_id': current_user,
                },
            )
    return 'OK'


class UserCreationRequest(BaseModel):
    username: str
    password: str


@app.post('/register_user')
async def register_user(cred: UserCreationRequest, request: Request):
    """Register the user.

    Sets the session and return OK when the user could be created,
    or return a JSON with the error field describing the problem.
    """
    registration_key = f'registration:{_client_key(request)}'
    retry_after = rate_limiter.acquire(
        registration_key,
        config.registration_rate_limit_attempts,
        config.registration_rate_limit_window_seconds,
    )
    if retry_after > 0:
        return _rate_limited('Too many registration attempts. Try again later.', retry_after)

    password_hash = await asyncio.to_thread(hash_password, cred.password)
    async with get_conn() as conn, transaction(conn):
        found = await fetch_one(
            conn,
            """
                SELECT 1 FROM
                    account_internal
                    WHERE username = :username
                """,
            {'username': cred.username},
        )
        if found is not None:
            return JSONResponse(
                {'error': 'An user with this name already exists'},
                status_code=status.HTTP_409_CONFLICT,
            )
        id_ = await execute(conn, 'INSERT INTO account DEFAULT VALUES')
        await execute(
            conn,
            """
                INSERT INTO account_internal(
                    id,
                    username,
                    password_hash,
                    password_salt)
                VALUES (
                    :id,
                    :username,
                    :password_hash,
                    :password_salt
                )
                """,
            {
                'id': id_,
                'username': cred.username,
                'password_hash': password_hash,
                'password_salt': '',
            },
        )
        request.session['name'] = cred.username
        request.session['id'] = id_
        return 'OK'


# identical to creation request, but keeping the name was confusing
class UserLoginRequest(BaseModel):
    username: str
    password: str


@app.post('/login')
async def login(cred: UserLoginRequest, request: Request):
    """Login an user

    Sets the session and return OK when the user could log in,
    or return a JSON with the error field describing the problem.
    """
    login_key = f'login:{_client_key(request)}'
    retry_after = rate_limiter.retry_after(
        login_key,
        config.login_rate_limit_attempts,
        config.login_rate_limit_window_seconds,
    )
    if retry_after > 0:
        return _rate_limited('Too many failed login attempts. Try again later.', retry_after)

    async with get_conn() as conn:
        found = await fetch_one(
            conn,
            """
            SELECT id, password_hash, password_salt FROM
                account_internal
                WHERE username = :username
            """,
            {'username': cred.username},
        )
    if found is None:
        rate_limiter.record(login_key, config.login_rate_limit_window_seconds)
        return JSONResponse(
            {'error': 'Invalid credentials'},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    valid, replacement_hash = await asyncio.to_thread(
        verify_password,
        cred.password,
        found['password_hash'],
        found['password_salt'],
    )
    if not valid:
        rate_limiter.record(login_key, config.login_rate_limit_window_seconds)
        return JSONResponse(
            {'error': 'Invalid credentials'},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if replacement_hash is not None:
        async with get_conn() as conn, transaction(conn):
            await execute(
                conn,
                """
                UPDATE account_internal
                SET password_hash = :password_hash, password_salt = ''
                WHERE id = :id
                """,
                {
                    'id': found['id'],
                    'password_hash': replacement_hash,
                },
            )
    request.session['name'] = cred.username
    request.session['id'] = found['id']
    return 'OK'


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str


@app.post('/account/password')
async def change_password(cred: PasswordChangeRequest, request: Request):
    """Change the password of a password-based account."""
    current_user = request.session.get('id', 1)
    if current_user == 1:
        return JSONResponse(
            {'error': 'Not logged in, cannot change password'},
            status_code=status.HTTP_403_FORBIDDEN,
        )
    async with get_conn() as conn:
        found = await fetch_one(
            conn,
            """
            SELECT id, password_hash, password_salt FROM
                account_internal
                WHERE id = :id
            """,
            {'id': current_user},
        )
    if found is None:
        return JSONResponse(
            {'error': 'This account does not have a password'},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    valid, _ = await asyncio.to_thread(
        verify_password,
        cred.current_password,
        found['password_hash'],
        found['password_salt'],
    )
    if not valid:
        return JSONResponse(
            {'error': 'Invalid current password'},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    new_hash = await asyncio.to_thread(hash_password, cred.new_password)
    async with get_conn() as conn, transaction(conn):
        await execute(
            conn,
            """
            UPDATE account_internal
            SET password_hash = :password_hash, password_salt = ''
            WHERE id = :id
            """,
            {'id': current_user, 'password_hash': new_hash},
        )
    request.session.clear()
    return 'OK'


class DeleteAccountRequest(BaseModel):
    confirm_username: str


@app.post('/account/delete')
async def delete_account(req: DeleteAccountRequest, request: Request):
    """Permanently delete the current account and all of its personal data."""
    current_user = request.session.get('id', 1)
    if current_user == 1:
        return JSONResponse(
            {'error': 'Not logged in, cannot delete account'},
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if req.confirm_username != request.session.get('name'):
        return JSONResponse(
            {'error': 'Username confirmation does not match'},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    async with get_conn() as conn, transaction(conn):
        for table in (
            'card_user_state',
            'revlog',
            'card_trouble',
            'card_note',
            'latest_language',
        ):
            await execute(
                conn,
                f'DELETE FROM {table} WHERE account_id = :account_id',
                {'account_id': current_user},
            )
        await execute(
            conn,
            'DELETE FROM account WHERE id = :account_id',
            {'account_id': current_user},
        )
    request.session.clear()
    return 'OK'


class NoteAboutCard(BaseModel):
    from_id: int
    to_id: int
    hint: str
    explanation: str


@app.post('/take_note')
async def take_note(note: NoteAboutCard, request: Request):
    """Store a note about a card.

    The user can register a note about a card, to be shown next time they
    get the same sentence.
    There are two notes: the hint, which is shown before an answer, and the
    explanation, shown after.
    """
    current_user = request.session.get('id', 1)
    if current_user == 1:
        return JSONResponse(
            {'error': 'Not logged in, cannot take notes'},
            status_code=status.HTTP_403_FORBIDDEN,
        )
    async with get_conn() as conn, transaction(conn):
        await execute(
            conn,
            get_sql('upsert_card_notes'),
            {
                'from_id': note.from_id,
                'to_id': note.to_id,
                'account_id': current_user,
                'hint': note.hint,
                'explanation': note.explanation,
            },
        )


@app.get('/my_revision_stats')
async def my_revision_stats(request: Request):
    """Provide daily revision stats.

    The result is an array that for every day (UTC) reports how many
    reviews were there and how many were correct.
    """
    current_user = request.session.get('id', 1)
    if current_user == 1:
        return JSONResponse(
            {'error': 'Not logged in, cannot get statistics'},
            status_code=status.HTTP_403_FORBIDDEN,
        )
    async with get_conn() as conn:
        return await fetch_all(
            conn,
            get_sql('get_user_stats'),
            {'account_id': current_user},
        )


@app.get('/download/revision_logs.zip')
async def revision_logs(request: Request):
    """Retrieve the revision log as a ZIP archive with a license README."""
    current_user = request.session.get('id', 1)
    if current_user == 1:
        return JSONResponse(
            {'error': 'Not logged in, cannot get revision data'},
            status_code=status.HTTP_403_FORBIDDEN,
        )

    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        async with get_conn() as conn:
            cursor = await conn.execute(get_sql('get_all_user_reviews'), {'account_id': current_user})
            try:
                with archive.open('revision_logs.jsonl', 'w') as log_file:
                    async for record in cursor:
                        row = dict(record)
                        decode_json_field(row, 'answers')
                        decode_json_field(row, 'expected_answers')
                        decode_json_field(row, 'to_tokens')
                        row['correct'] = bool(row['correct'])
                        log_file.write(
                            json.dumps(row, ensure_ascii=False, separators=(',', ':')).encode('utf-8') + b'\n'
                        )
            finally:
                await cursor.close()
        archive.writestr('README.md', EXPORT_README)

    return Response(
        content=archive_buffer.getvalue(),
        media_type='application/zip',
        headers={'Content-Disposition': 'attachment; filename="grammar-quiz-review-logs.zip"'},
    )
