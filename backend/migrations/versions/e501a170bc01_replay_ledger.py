"""Isolated read replay ledger with independent duplicate tombstones."""
from alembic import op

revision = "e501a170bc01"
down_revision = "c728c4191c0a"


def upgrade():
    op.execute("""
        CREATE TABLE replay_runs (
            id uuid PRIMARY KEY,
            source_id int NOT NULL REFERENCES registered_apis(id) ON DELETE RESTRICT,
            sandbox_id int NOT NULL REFERENCES registered_apis(id) ON DELETE RESTRICT,
            CHECK (source_id <> sandbox_id),
            revision int NOT NULL CHECK (revision > 0),
            dataset varchar(32) NOT NULL,
            route_key varchar(32) NOT NULL,
            fixture_pid int NOT NULL CHECK (fixture_pid > 0),
            attested boolean NOT NULL CHECK (attested),
            started timestamptz NOT NULL DEFAULT clock_timestamp(),
            expires timestamptz NOT NULL,
            stopped timestamptz,
            remaining int NOT NULL CHECK (remaining BETWEEN 0 AND 5000)
        )
    """)
    op.execute("CREATE UNIQUE INDEX one_live_replay ON replay_runs ((true)) WHERE stopped IS NULL")
    op.execute("CREATE TABLE replay_seen (original_id uuid PRIMARY KEY)")
    op.execute("""
        CREATE TABLE replay_attempts (
            id uuid PRIMARY KEY,
            run_id uuid NOT NULL REFERENCES replay_runs(id) ON DELETE RESTRICT,
            original_id uuid UNIQUE NOT NULL REFERENCES replay_seen(original_id) ON DELETE RESTRICT,
            method varchar(3) DEFAULT 'GET' NOT NULL CHECK (method = 'GET'),
            reserved timestamptz NOT NULL DEFAULT clock_timestamp(),
            finished timestamptz,
            queue_ms double precision NOT NULL CHECK (queue_ms BETWEEN 0 AND 2000),
            transport_ms double precision CHECK (transport_ms BETWEEN 0 AND 60000),
            status int CHECK (status BETWEEN 100 AND 599),
            outcome varchar(16) NOT NULL DEFAULT 'unknown'
                CHECK (outcome IN ('unknown','denied','response','timeout','invalid','failed')),
            CHECK ((outcome='response') = (status IS NOT NULL)),
            CHECK (finished IS NOT NULL OR outcome='unknown')
        )
    """)


def downgrade():
    op.execute("""
        LOCK TABLE registered_apis, replay_runs, replay_attempts, replay_seen IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT FROM registered_apis WHERE environment='sandbox')
             OR EXISTS (SELECT FROM replay_runs) OR EXISTS (SELECT FROM replay_seen)
          THEN RAISE EXCEPTION 'replay records retained';
          END IF;
        END $$
    """)
    for name in ("replay_attempts", "replay_seen", "replay_runs"):
        op.drop_table(name)
