from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SHADOWAPM_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ShadowAPM"

    environment: Literal[
        "development",
        "test",
        "production",
    ] = "development"

    db_host: str = "127.0.0.1"
    db_port: int = 5432
    db_name: str = "shadowapm"
    db_user: str = "shadowapm_app"
    db_password: SecretStr = SecretStr("")

    proxy_original_api_id: int | None = Field(default=None, ge=1, le=2147483647)
    telemetry_enabled: bool = False
    observation_capacity: int = Field(default=100, ge=1, le=100)


settings = Settings()
