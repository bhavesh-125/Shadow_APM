
from datetime import datetime

from pydantic import Field

from backend.app.schemas.base import SchemaBase


class DiagnosticReportCreate(SchemaBase):
    experiment_id: int | None = None

    anomaly_alert_id: int | None = None

    observed_evidence: str = Field(
        min_length=1,
    )

    possible_causes: str = Field(
        min_length=1,
    )

    unknown_information: str | None = None

    confidence_score: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )


class DiagnosticReportRead(SchemaBase):
    id: int
    experiment_id: int | None
    anomaly_alert_id: int | None
    observed_evidence: str
    possible_causes: str
    unknown_information: str | None
    confidence_score: float | None
    created_at: datetime
