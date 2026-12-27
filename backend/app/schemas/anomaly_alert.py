
from datetime import datetime

from pydantic import Field

from backend.app.schemas.base import SchemaBase


class AnomalyAlertCreate(SchemaBase):
    experiment_id: int | None = None

    telemetry_metric_id: int | None = None

    anomaly_type: str = Field(
        min_length=3,
        max_length=100,
    )

    anomaly_score: float

    description: str | None = Field(
        default=None,
        max_length=500,
    )


class AnomalyAlertRead(SchemaBase):
    id: int
    experiment_id: int | None
    telemetry_metric_id: int | None
    anomaly_type: str
    anomaly_score: float
    description: str | None
    detected_at: datetime
