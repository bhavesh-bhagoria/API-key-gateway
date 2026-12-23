
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    ADMIN_API_KEY: str

    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6380

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()  # type: ignore[call-arg]
