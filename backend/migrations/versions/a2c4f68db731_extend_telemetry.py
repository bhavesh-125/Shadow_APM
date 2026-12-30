"""Store correlated original observations alongside legacy metrics."""
from alembic import op
import sqlalchemy as sa


revision = "a2c4f68db731"
down_revision = "b975ddffbd13"
table = "telemetry_metrics"
outcome = """
(
    source IS NULL AND registered_api_id IS NULL AND correlation_id IS NULL
    AND error_type IS NULL AND client_status_code IS NULL AND status_code IS NOT NULL
) OR (
    source IS NOT NULL AND source = 'original' AND registered_api_id IS NOT NULL
    AND correlation_id IS NOT NULL AND http_method = 'GET'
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
"""


def upgrade() -> None:
    op.add_column(table, sa.Column("registered_api_id", sa.Integer()))
    op.add_column(table, sa.Column("correlation_id", sa.Uuid()))
    op.add_column(table, sa.Column("source", sa.String(16)))
    op.add_column(table, sa.Column("error_type", sa.String(32)))
    op.add_column(table, sa.Column("client_status_code", sa.Integer()))
    op.alter_column(table, "status_code", nullable=True)
    op.create_foreign_key("fk_metric_api", table, "registered_apis",
                          ["registered_api_id"], ["id"], ondelete="RESTRICT")
    op.create_check_constraint("ck_telemetry_outcome", table, outcome)
    op.create_index("ix_telemetry_api_time", table, ["registered_api_id", "recorded_at"])
    op.create_index("ix_telemetry_metrics_correlation_id", table, ["correlation_id"])


def downgrade() -> None:
    # Hold the lock through the schema change so concurrent inserts cannot slip in.
    op.execute("LOCK TABLE telemetry_metrics IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM telemetry_metrics WHERE source IS NOT NULL) THEN
                RAISE EXCEPTION 'Refusing to discard correlated telemetry';
            END IF;
        END $$;
    """)
    op.drop_constraint("ck_telemetry_outcome", table, type_="check")
    op.alter_column(table, "status_code", nullable=False)
    op.drop_index("ix_telemetry_api_time", table_name=table)
    op.drop_index("ix_telemetry_metrics_correlation_id", table_name=table)
    op.drop_constraint("fk_metric_api", table, type_="foreignkey")
    for column in ("registered_api_id", "correlation_id", "source", "error_type", "client_status_code"):
        op.drop_column(table, column)
