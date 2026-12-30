
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from backend.app.schemas.base import SchemaBase


class TelemetryMetricCreate(SchemaBase):
    experiment_id: int | None = None

    http_method: Literal[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "HEAD",
        "OPTIONS",
    ]

    endpoint: str = Field(
        min_length=1,
        max_length=255,
    )

    status_code: int = Field(
        ge=100,
        le=599,
    )

    duration_ms: float = Field(
        ge=0,
        allow_inf_nan=False,
    )


GATEWAY_STATUS = {
    "cancelled": None,
    "pool_timeout": 503,
    "overall_timeout": 504,
    "read_timeout": 504,
    "write_timeout": 504,
    "connect_timeout": 504,
    "transport_timeout": 504,
    "protocol_error": 502,
    "transport_error": 502,
    "unsupported_response": 502,
}


class OriginalMetricCreate(SchemaBase):
    registered_api_id: int = Field(gt=0)
    correlation_id: UUID
    source: Literal["original"]
    http_method: Literal["GET", "POST"]
    endpoint: str = Field(
        max_length=255,
        pattern=r"^(/[a-zA-Z_-][a-zA-Z0-9_-]*|/\{[a-zA-Z_][a-zA-Z0-9_]*\})+$",
    )
    duration_ms: float = Field(ge=0, lt=1e308, allow_inf_nan=False)
    recorded_at: AwareDatetime
    status_code: int | None = Field(ge=100, le=599)
    client_status_code: int | None = Field(ge=100, le=599)
    error_type: str | None

    @model_validator(mode="after")
    def check_outcome(self):
        if self.error_type is None:
            if self.status_code is None or self.client_status_code != self.status_code:
                raise ValueError("Missing or inconsistent upstream status")
        elif (
            self.error_type not in GATEWAY_STATUS
            or self.client_status_code != GATEWAY_STATUS[self.error_type]
        ):
            raise ValueError("Invalid gateway outcome")
        return self


class TelemetryMetricRead(SchemaBase):
    id: int
    experiment_id: int | None
    http_method: str
    endpoint: str
    status_code: int | None
    registered_api_id: int | None = None
    correlation_id: UUID | None = None
    source: str | None = None
    error_type: str | None = None
    client_status_code: int | None = None
    duration_ms: float
    recorded_at: datetime
