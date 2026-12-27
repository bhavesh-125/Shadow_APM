
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class DiagnosticReport(Base):
    __tablename__ = "diagnostic_reports"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    experiment_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("experiments.id"),
        nullable=True,
        index=True,
    )

    anomaly_alert_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("anomaly_alerts.id"),
        nullable=True,
        index=True,
    )

    observed_evidence: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    possible_causes: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    unknown_information: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    confidence_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
