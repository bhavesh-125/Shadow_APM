"""Allow POST in the correlated observation constraint."""
from alembic import op


revision = "c728c4191c0a"
down_revision = "a2c4f68db731"
previous = """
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


def _replace(rule: str) -> None:
    op.drop_constraint("ck_telemetry_outcome", "telemetry_metrics", type_="check")
    op.create_check_constraint("ck_telemetry_outcome", "telemetry_metrics", rule)


def upgrade() -> None:
    _replace(previous.replace("http_method = 'GET'", "http_method IN ('GET', 'POST')"))


def downgrade() -> None:
    op.execute("LOCK TABLE telemetry_metrics IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM telemetry_metrics
                       WHERE source IS NOT NULL AND http_method = 'POST') THEN
                RAISE EXCEPTION 'Refusing to discard correlated POST telemetry';
            END IF;
        END $$;
    """)
    _replace(previous)
