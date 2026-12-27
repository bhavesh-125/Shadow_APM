
from backend.app.models import (
    AnomalyAlert,
    Base,
    DiagnosticReport,
    Experiment,
    ExperimentEvent,
    TelemetryMetric,
)


def test_all_models_are_registered():
    expected_tables = {
        "experiments",
        "experiment_events",
        "telemetry_metrics",
        "anomaly_alerts",
        "diagnostic_reports",
        "registered_apis",
    }

    assert set(Base.metadata.tables.keys()) == expected_tables


def test_experiment_model_columns_and_defaults():
    table = Experiment.__table__

    assert table.c.name.nullable is False
    assert table.c.fault_type.nullable is False
    assert table.c.intensity.nullable is False
    assert table.c.duration_seconds.nullable is False
    assert table.c.status.server_default is not None
    assert table.c.created_at.server_default is not None


def test_experiment_event_foreign_key():
    table = ExperimentEvent.__table__

    foreign_keys = {
        fk.target_fullname
        for fk in table.c.experiment_id.foreign_keys
    }

    assert "experiments.id" in foreign_keys
    assert table.c.experiment_id.nullable is False


def test_telemetry_metric_relationship_and_optional_experiment():
    table = TelemetryMetric.__table__

    foreign_keys = {
        fk.target_fullname
        for fk in table.c.experiment_id.foreign_keys
    }

    assert "experiments.id" in foreign_keys
    assert table.c.experiment_id.nullable is True
    assert table.c.endpoint.nullable is False
    assert table.c.duration_ms.nullable is False


def test_anomaly_alert_foreign_keys():
    table = AnomalyAlert.__table__

    foreign_keys = {
        fk.target_fullname
        for column in table.columns
        for fk in column.foreign_keys
    }

    assert "experiments.id" in foreign_keys
    assert "telemetry_metrics.id" in foreign_keys
    assert table.c.experiment_id.nullable is True
    assert table.c.telemetry_metric_id.nullable is True


def test_diagnostic_report_foreign_keys_and_evidence():
    table = DiagnosticReport.__table__

    foreign_keys = {
        fk.target_fullname
        for column in table.columns
        for fk in column.foreign_keys
    }

    assert "experiments.id" in foreign_keys
    assert "anomaly_alerts.id" in foreign_keys
    assert table.c.observed_evidence.nullable is False
    assert table.c.possible_causes.nullable is False
    assert table.c.unknown_information.nullable is True
    assert table.c.confidence_score.nullable is True
