import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import Field, PrivateAttr, ValidationError, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Use uvicorn's configured logger so startup messages appear when serving the app.
logger = logging.getLogger('uvicorn.error')


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=False,
        env_file='.env',
        env_file_encoding='utf-8',
        extra='ignore',
    )

    sqlite_db_path: Path = Path('grammar_quiz.sqlite3')
    sso_google_client_id: str | None = None
    sso_google_secret: str | None = None
    sso_discord_client_id: str | None = None
    sso_discord_secret: str | None = None
    secret_session_key: str
    session_cookie_secure: bool = False
    session_cookie_same_site: Literal['lax', 'strict', 'none'] = 'lax'
    login_rate_limit_attempts: int = Field(default=10, gt=0)
    login_rate_limit_window_seconds: int = Field(default=900, gt=0)
    registration_rate_limit_attempts: int = Field(default=10, gt=0)
    registration_rate_limit_window_seconds: int = Field(default=3600, gt=0)

    _sources: dict[str, str] = PrivateAttr(default_factory=dict)

    @field_validator('session_cookie_same_site', mode='before')
    @classmethod
    def _validate_same_site(cls, value: object, info: ValidationInfo) -> object:
        if not isinstance(value, str):
            return value
        policy = value.lower()
        if policy == 'none' and not info.data.get('session_cookie_secure'):
            raise ValueError('SameSite=None requires SESSION_COOKIE_SECURE=true')
        return policy

    @property
    def sources(self) -> dict[str, str]:
        """Map environment variable names to where their values came from."""
        return dict(self._sources)

    def __init__(self, **data):
        env_file = data.get('_env_file', self.model_config.get('env_file'))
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
        sources, env_file_paths, loaded_env_files = self._determine_sources(data, env_file)
        self._sources = sources
        if loaded_env_files:
            logger.info('Found .env file: %s', ', '.join(str(path) for path in loaded_env_files))
        elif env_file_paths:
            logger.info('No .env file found (looked for: %s)', ', '.join(str(path) for path in env_file_paths))
        else:
            logger.info('No .env file configured')
        for env_name, source in self._sources.items():
            logger.info('%s loaded from %s', env_name, source)

    def _determine_sources(self, data: dict, env_file: object) -> tuple[dict[str, str], list[Path], list[Path]]:
        explicit_fields = {name for name in type(self).model_fields if name in data}
        environment_names = {name.upper() for name in os.environ}
        dotenv_paths: list[Path] = []
        if isinstance(env_file, (list, tuple)):
            dotenv_paths = [Path(path) for path in env_file]
        elif isinstance(env_file, (str, Path)):
            dotenv_paths = [Path(env_file)]

        dotenv_origins: dict[str, Path] = {}
        loaded_env_files: list[Path] = []
        for path in dotenv_paths:
            if path.is_file():
                loaded_env_files.append(path)
                for name in dotenv_values(path):
                    dotenv_origins[name.upper()] = path

        sources: dict[str, str] = {}
        for field_name in type(self).model_fields:
            env_name = field_name.upper()
            if field_name in explicit_fields:
                source = 'initialization argument'
            elif env_name in environment_names:
                source = 'environment variable'
            elif env_name in dotenv_origins:
                source = f'.env file ({dotenv_origins[env_name]})'
            else:
                source = 'default value'
            sources[env_name] = source
        return sources, dotenv_paths, loaded_env_files


@lru_cache
def get_config() -> Config:
    return Config()
