
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator

from backend.app.schemas.base import SchemaBase
import ipaddress
import re

def validate_and_normalize_base_url(value: str) -> str:
    if not value or any(char.isspace() for char in value):
        raise ValueError("URL cannot be empty or contain whitespace.")

    try:
        parsed = urlsplit(value)

        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Only HTTP and HTTPS URLs are supported.")

        hostname = parsed.hostname

        if not hostname:
            raise ValueError("URL must contain a hostname.")

        if parsed.username is not None or parsed.password is not None:
            raise ValueError("URLs must not contain embedded credentials.")

        if "?" in value or "#" in value:
            raise ValueError("URLs must not contain query strings or fragments.")

        # Validate IP addresses, including IPv4 and IPv6.
        try:
            ipaddress.ip_address(hostname)
        except ValueError:
            # Otherwise, validate it as a DNS hostname.
            try:
                ascii_hostname = hostname.encode("idna").decode("ascii")
            except UnicodeError as exc:
                raise ValueError("Invalid hostname.") from exc

            ascii_hostname = ascii_hostname.rstrip(".")

            if not ascii_hostname or len(ascii_hostname) > 253:
                raise ValueError("Invalid hostname.")

            labels = ascii_hostname.split(".")

            hostname_pattern = re.compile(
                r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$"
            )

            if not all(hostname_pattern.fullmatch(label) for label in labels):
                raise ValueError("Invalid hostname.")

        # Accessing port validates its syntax and range.
        parsed.port

        if not parsed.netloc:
            raise ValueError("URL must contain a valid network location.")

    except ValueError as exc:
        raise ValueError(f"Invalid base URL: {exc}") from exc

    return value.rstrip("/")


class RegisteredAPICreate(SchemaBase):
    name: str = Field(min_length=3, max_length=150)
    base_url: str = Field(min_length=1, max_length=2048)

    environment: Literal[
        "development",
        "staging",
        "sandbox",
        "production",
    ] = "development"

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        return validate_and_normalize_base_url(value)


class RegisteredAPIUpdate(SchemaBase):
    name: str | None = Field(
        default=None,
        min_length=3,
        max_length=150,
    )

    base_url: str | None = Field(
        default=None,
        min_length=1,
        max_length=2048,
    )

    environment: Literal[
        "development",
        "staging",
        "sandbox",
        "production",
    ] | None = None

    is_active: bool | None = None

    @field_validator(
        "name",
        "base_url",
        "environment",
        "is_active",
        mode="before",
    )
    @classmethod
    def reject_null_updates(cls, value):
        if value is None:
            raise ValueError("Update fields cannot be null.")

        return value

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return value

        return validate_and_normalize_base_url(value)


class RegisteredAPIRead(SchemaBase):
    id: int
    name: str
    base_url: str
    environment: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
