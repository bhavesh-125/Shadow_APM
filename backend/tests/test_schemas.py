
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from backend.app.models import Experiment
from backend.app.schemas import (
    AnomalyAlertCreate,
    DiagnosticReportCreate,
    ExperimentCreate,
    ExperimentEventCreate,
    ExperimentRead,
    RegisteredAPICreate,
    TelemetryMetricCreate,
)


def test_experiment_create_valid_data():
    data = ExperimentCreate(
        name="Movie Booking Test",
        fault_type="latency",
        intensity=700,
        duration_seconds=30,
    )

    assert data.name == "Movie Booking Test"
    assert data.fault_type == "latency"


def test_experiment_create_rejects_invalid_data():
    with pytest.raises(ValidationError):
        ExperimentCreate(
            name="AB",
            fault_type="invalid",
            intensity=-10,
            duration_seconds=0,
        )

@pytest.mark.parametrize(
    "intensity",
    [float("inf"), float("-inf"), float("nan")],
)
def test_experiment_create_rejects_non_finite_intensity(intensity):
    with pytest.raises(ValidationError):
        ExperimentCreate(
            name="Movie Booking Test",
            fault_type="latency",
            intensity=intensity,
            duration_seconds=30,
        )


def test_experiment_create_rejects_extra_fields():
    with pytest.raises(ValidationError):
        ExperimentCreate(
            name="Movie Booking Test",
            fault_type="latency",
            intensity=700,
            duration_seconds=30,
            status="running",
        )


def test_experiment_read_from_orm_model():
    experiment = Experiment(
        id=1,
        name="Movie Booking Test",
        fault_type="latency",
        intensity=700,
        duration_seconds=30,
        status="pending",
        created_at=datetime.now(timezone.utc),
    )

    result = ExperimentRead.model_validate(experiment)

    assert result.id == 1
    assert result.status == "pending"


def test_experiment_event_create_valid_data():
    data = ExperimentEventCreate(
        event_type="started",
        message="Experiment started successfully",
    )

    assert data.event_type == "started"


def test_experiment_event_create_rejects_client_experiment_id():
    with pytest.raises(ValidationError):
        ExperimentEventCreate(
            event_type="started",
            experiment_id=1,
        )


def test_telemetry_metric_create_valid_data():
    data = TelemetryMetricCreate(
        http_method="GET",
        endpoint="/movies",
        status_code=200,
        duration_ms=125.45,
    )

    assert data.experiment_id is None
    assert data.duration_ms == 125.45


def test_telemetry_metric_create_rejects_invalid_data():
    with pytest.raises(ValidationError):
        TelemetryMetricCreate(
            http_method="INVALID",
            endpoint="/movies",
            status_code=99,
            duration_ms=-10,
        )

@pytest.mark.parametrize(
    "duration_ms",
    [float("inf"), float("-inf"), float("nan")],
)
def test_telemetry_metric_create_rejects_non_finite_duration(duration_ms):
    with pytest.raises(ValidationError):
        TelemetryMetricCreate(
            http_method="GET",
            endpoint="/movies",
            status_code=200,
            duration_ms=duration_ms,
        )


def test_anomaly_alert_create_accepts_negative_score():
    data = AnomalyAlertCreate(
        anomaly_type="high_latency",
        anomaly_score=-0.72,
        description="Response time exceeded baseline",
    )

    assert data.anomaly_score == -0.72


def test_diagnostic_report_create_valid_data():
    data = DiagnosticReportCreate(
        observed_evidence="Response time increased",
        possible_causes="Dependency may be slow",
        unknown_information="Internal dependency is not instrumented",
        confidence_score=0.85,
    )

    assert data.confidence_score == 0.85


def test_diagnostic_report_rejects_invalid_confidence():
    with pytest.raises(ValidationError):
        DiagnosticReportCreate(
            observed_evidence="Response time increased",
            possible_causes="Dependency may be slow",
            confidence_score=1.5,
        )

@pytest.mark.parametrize(
    "base_url",
    [
        "ftp://example.com",
        "example.com",
        "http://user:password@example.com",
        "http://example.com?token=123",
        "http://example.com#section",
        "http://localhost:9001?",
        "http://localhost:9001#",
        "http://example.com:99999",
        "http://bad_host:9001",
        "http://localhost/some path",
    ],
)
def test_registered_api_create_rejects_invalid_base_url(base_url):
    with pytest.raises(ValidationError):
        RegisteredAPICreate(
            name="Movie Booking API",
            base_url=base_url,
        )


def test_registered_api_create_normalizes_trailing_slash():
    data = RegisteredAPICreate(
        name="Movie Booking API",
        base_url="http://localhost:9001/",
    )

    assert data.base_url == "http://localhost:9001"
