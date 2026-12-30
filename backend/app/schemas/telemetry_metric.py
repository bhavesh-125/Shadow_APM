
from datetime import datetime
from typing import Literal

from pydantic import Field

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


class TelemetryMetricRead(SchemaBase):
    id: int
    experiment_id: int | None
    http_method: str
    endpoint: str
    status_code: int
    duration_ms: float
    recorded_at: datetime
