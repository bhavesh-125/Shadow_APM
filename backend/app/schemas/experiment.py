
from datetime import datetime
from typing import Literal

from pydantic import Field

from backend.app.schemas.base import SchemaBase


class ExperimentCreate(SchemaBase):
    name: str = Field(
        min_length=3,
        max_length=150,
    )

    fault_type: Literal[
        "latency",
        "http_error",
        "timeout",
        "dependency_failure",
    ]

    intensity: float = Field(
        gt=0,
        allow_inf_nan=False,
    )

    duration_seconds: int = Field(
        gt=0,
    )


class ExperimentRead(SchemaBase):
    id: int
    name: str
    fault_type: str
    intensity: float
    duration_seconds: int
    status: str
    created_at: datetime
