from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False)

    sqlite_db_path: Path = Path('grammar_quiz.sqlite3')
    sso_google_client_id: str
    sso_google_secret: str
    secret_session_key: str
