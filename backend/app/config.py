import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LocalProfile(BaseModel):
    """Explicit additional read-only fixture binding in the reserved demo range."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    api_id: int = Field(ge=1, le=2147483647)
    port: int = Field(ge=9200, le=9299)
    base_path: str = Field(pattern=r"^(/[a-zA-Z0-9_-]+)+$", max_length=100)
    routes: tuple[str, ...] = Field(min_length=1, max_length=64)
    query_key: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]{0,31}$")
    query_max: int = Field(default=100, ge=1, le=999999999)

    @property
    def origin(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @model_validator(mode="after")
    def check_routes(self):
        shapes = set()
        for route in self.routes:
            if (not route.startswith(self.base_path + "/") or len(route) > 255
                    or not re.fullmatch(r"(/[a-zA-Z_-][a-zA-Z0-9_-]*|/\{[a-zA-Z_][a-zA-Z0-9_]*\})+", route)):
                raise ValueError("Invalid route or base path")
            shapes.add(re.sub(r"\{[^}]+\}", "{}", route))
        if len(shapes) != len(self.routes):
            raise ValueError("Conflicting route templates")
        return self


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
    # Keep optional SHIELD parsing outside application startup.
    shield_enabled: bool | None = Field(default=False, repr=False, exclude=True)
    shield_policies: str = Field(default="", repr=False, exclude=True)
    observation_capacity: int = Field(default=100, ge=1, le=100)
    proxy_profiles: tuple[LocalProfile, ...] = Field(default=(), max_length=16)

    @field_validator("shield_enabled", mode="before")
    @classmethod
    def safe_activation(cls, value: object) -> bool | None:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return {"true": True, "false": False}.get(value.strip().lower())
        return None

    @model_validator(mode="after")
    def unique_bindings(self):
        ids = {self.proxy_original_api_id}
        ports = set()
        for profile in self.proxy_profiles:
            if profile.api_id in ids or profile.port in ports:
                raise ValueError("Conflicting local profile binding")
            ids.add(profile.api_id)
            ports.add(profile.port)
        return self


settings = Settings()
