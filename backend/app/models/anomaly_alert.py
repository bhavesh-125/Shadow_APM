
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class AnomalyAlert(Base):
    __tablename__ = "anomaly_alerts"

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

    telemetry_metric_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("telemetry_metrics.id"),
        nullable=True,
        index=True,
    )

    anomaly_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    anomaly_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
