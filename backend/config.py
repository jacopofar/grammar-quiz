from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False)

    sqlite_db_path: Path = Path('grammar_quiz.sqlite3')
    sso_google_client_id: str | None = None
    sso_google_secret: str | None = None
    sso_discord_client_id: str | None = None
    sso_discord_secret: str | None = None
    secret_session_key: str

    def __init__(self, **data):
        try:
            super().__init__(**data)
        except ValidationError as exc:
            missing = []
            invalid = []
            for error in exc.errors():
                field = str(error['loc'][0]) if error['loc'] else 'unknown'
                env_name = field.upper()
                if error['type'] == 'missing':
                    missing.append(env_name)
                else:
                    invalid.append(f'{env_name}: {error["msg"]}')
            lines = ['Configuration error.']
            if missing:
                lines.append('Missing required environment variables:')
                lines.extend(f'  - {name}' for name in missing)
            if invalid:
                lines.append('Invalid environment variables:')
                lines.extend(f'  - {problem}' for problem in invalid)
            lines.append('See env.list for the required variables.')
            raise SystemExit('\n'.join(lines)) from None
