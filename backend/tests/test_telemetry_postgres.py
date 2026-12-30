from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import inspect, select
from sqlalchemy.exc import DBAPIError, IntegrityError

from backend.app.models import RegisteredAPI, TelemetryMetric
from backend.app.schemas.telemetry_metric import OriginalMetricCreate, TelemetryMetricRead
from backend.tests.stage3_cluster import migrate
from backend.tests import stage3_cluster


OLD = "b975ddffbd13"
metrics = TelemetryMetric.__table__


def sample(**overrides):
    values = dict(
        registered_api_id=7, correlation_id=uuid4(), http_method="GET",
        source="original", endpoint="/items/{id}", recorded_at=datetime.now(timezone.utc),
        duration_ms=12.5, status_code=200, client_status_code=200, error_type=None,
    )
    return values | overrides


@pytest.mark.parametrize("invalid", [
    {"endpoint": "/items/123"}, {"endpoint": "/items?secret=value"},
    {"headers": {}}, {"body": "payload"}, {"correlation_id": "invalid"},
    {"error_type": "raw exception"}, {"client_status_code": 502},
    {"duration_ms": float("nan")}, {"status_code": None}, {"source": "unknown"},
])
def test_reject_unsafe_observation(invalid):
    with pytest.raises(ValidationError):
        OriginalMetricCreate.model_validate(sample(**invalid))


def test_historical_round_trip(isolated_pg):
    migrate(isolated_pg, OLD)
    with isolated_pg.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO telemetry_metrics(http_method, endpoint, status_code, duration_ms) "
            "VALUES ('GET','/legacy',200,4.25), ('POST','/legacy',503,0)"
        )
        before = conn.exec_driver_sql("SELECT * FROM telemetry_metrics ORDER BY id").all()
    migrate(isolated_pg, "head")
    with isolated_pg.connect() as conn:
        rows = conn.execute(select(metrics).order_by(metrics.c.id)).mappings().all()
        assert len(rows) == 2
        for old, row in zip(before, rows):
            assert all(row[k] == v for k, v in old._mapping.items())
            assert all(row[k] is None for k in set(row) - set(old._mapping))
            assert TelemetryMetricRead.model_validate(row).correlation_id is None
        assert len(inspect(conn).get_indexes("telemetry_metrics")) == 4
    migrate(isolated_pg, OLD, downgrade=True)
    with isolated_pg.connect() as conn:
        assert conn.exec_driver_sql("SELECT * FROM telemetry_metrics ORDER BY id").all() == before
        assert conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == OLD
    migrate(isolated_pg, "head")


def test_refuse_mismatched_cluster_before_ddl(isolated_pg, monkeypatch):
    # Deliberately mismatch the expected identity, never point at a different server.
    with isolated_pg.connect() as conn:
        with monkeypatch.context() as patch:
            patch.setattr(stage3_cluster, "USER", "unexpected_role")
            with pytest.raises(RuntimeError, match="Refusing non-fixture"):
                migrate(isolated_pg, "head")
        assert inspect(conn).get_table_names() == []


def test_outcomes_and_loss_guard(stage3_db):
    samples = [
        sample(), sample(status_code=503, client_status_code=503),
        sample(status_code=None, client_status_code=502, error_type="transport_error"),
        sample(client_status_code=504, error_type="overall_timeout"),
        sample(client_status_code=None, error_type="cancelled"),
    ]
    with stage3_db.begin() as conn:
        conn.execute(RegisteredAPI.__table__.insert().values(
            id=7, name="Fixture", base_url="http://127.0.0.1:9001"))
        for event in samples:
            conn.execute(metrics.insert().values(**OriginalMetricCreate(**event).model_dump()))
        for invalid in (
            dict(registered_api_id=8), dict(correlation_id=None), dict(source=None),
            dict(source="sandbox"), dict(error_type="raw"), dict(client_status_code=504),
            dict(status_code=700), dict(duration_ms=-1), dict(status_code=None),
        ):
            with pytest.raises(IntegrityError), conn.begin_nested():
                conn.execute(metrics.insert().values(**sample(**invalid)))
    with pytest.raises(DBAPIError, match="Refusing to discard"):
        migrate(stage3_db, OLD, downgrade=True)
    with stage3_db.connect() as conn:
        rows = conn.execute(select(metrics).order_by(metrics.c.id)).mappings().all()
        assert len(rows) == len(samples)
        for row, event in zip(rows, samples):
            assert all(row[k] == v for k, v in event.items())


def test_post_constraint_round_trip(isolated_pg):
    migrate(isolated_pg, "a2c4f68db731")
    with isolated_pg.begin() as conn:
        conn.execute(RegisteredAPI.__table__.insert().values(
            id=7, name="Fixture", base_url="http://127.0.0.1:9001"))
        conn.execute(metrics.insert().values(**sample()))
    migrate(isolated_pg, "head")
    migrate(isolated_pg, "a2c4f68db731", downgrade=True)
    migrate(isolated_pg, "head")
    with isolated_pg.begin() as conn:
        conn.execute(metrics.insert().values(**sample(http_method="POST")))
    with pytest.raises(DBAPIError, match="Refusing to discard"):
        migrate(isolated_pg, "a2c4f68db731", downgrade=True)
    with isolated_pg.connect() as conn:
        assert conn.scalars(select(metrics.c.http_method).order_by(metrics.c.id)).all() == ["GET", "POST"]
