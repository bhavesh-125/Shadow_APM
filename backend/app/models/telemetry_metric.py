
from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base


class TelemetryMetric(Base):
    __tablename__ = "telemetry_metrics"
    __table_args__ = (
        Index("ix_telemetry_api_time", "registered_api_id", "recorded_at"),
        CheckConstraint("""
(
    source IS NULL AND registered_api_id IS NULL AND correlation_id IS NULL
    AND error_type IS NULL AND client_status_code IS NULL AND status_code IS NOT NULL
) OR (
    source IS NOT NULL AND source = 'original' AND registered_api_id IS NOT NULL
    AND correlation_id IS NOT NULL AND http_method IN ('GET', 'POST')
    AND duration_ms >= 0 AND duration_ms < 1e308
    AND (status_code IS NULL OR status_code BETWEEN 100 AND 599)
    AND (
        (error_type IS NULL AND status_code IS NOT NULL AND client_status_code IS NOT NULL
         AND client_status_code = status_code)
        OR (error_type IS NOT NULL AND (
            (error_type = 'cancelled' AND client_status_code IS NULL)
            OR (client_status_code IS NOT NULL AND (
                (error_type = 'pool_timeout' AND client_status_code = 503)
                OR (error_type IN ('overall_timeout','connect_timeout','read_timeout',
                                   'write_timeout','transport_timeout') AND client_status_code = 504)
                OR (error_type IN ('protocol_error','transport_error','unsupported_response')
                    AND client_status_code = 502)
            ))
        ))
    )
)
""", name="ck_telemetry_outcome"),
    )

    registered_api_id: Mapped[int | None] = mapped_column(
        ForeignKey("registered_apis.id", ondelete="RESTRICT")
    )
    correlation_id: Mapped[UUID | None] = mapped_column(index=True)
    source: Mapped[str | None] = mapped_column(String(16))
    error_type: Mapped[str | None] = mapped_column(String(32))
    client_status_code: Mapped[int | None]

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

    http_method: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    endpoint: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    status_code: Mapped[int | None]

    duration_ms: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
