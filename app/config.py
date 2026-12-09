from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Centralized app configuration, loaded from .env.

    Using pydantic-settings means every config value is validated and
    type-checked at startup -- if DATABASE_URL is missing, the app fails
    immediately with a clear error instead of crashing later mid-request.
    """

    database_url: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    test_database_url: str | None = None  # only needed when running pytest

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


# Single shared settings instance, imported everywhere else in the app
settings = Settings()
