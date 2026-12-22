from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False)

    pg_conn_str: PostgresDsn
    sso_google_client_id: str
    sso_google_secret: str
    secret_session_key: str
