"""Single dedicated connection. A timeout permanently quarantines its lane."""
import asyncio
from concurrent.futures import ThreadPoolExecutor

from psycopg.errors import UniqueViolation
from psycopg.pq import TransactionStatus

from backend.app.echo.contracts import require
from backend.app.echo.wire import verify_owner
from backend.app.proxy.policy import Registration, authorize_destination


# Materialize the two independently pinned rows under a shared lock in each
# statement. A change, even to an equivalent spelling, requires a fresh grant.
_BINDINGS = """
WITH bindings AS MATERIALIZED (
    SELECT id FROM registered_apis WHERE is_active AND (
        (id=%s AND environment='development' AND base_url=%s)
        OR (id=%s AND environment='sandbox' AND base_url=%s)
    ) FOR SHARE
)
"""
_RESERVE = _BINDINGS + """
, budget AS (
    UPDATE replay_runs SET remaining=remaining-1 WHERE id=%s AND source_id=%s
    AND sandbox_id=%s AND revision=%s AND remaining>0 AND stopped IS NULL
    AND expires>clock_timestamp() AND (SELECT count(*) FROM bindings)=2 RETURNING id
), seen AS (
    INSERT INTO replay_seen SELECT %s FROM budget RETURNING original_id
)
INSERT INTO replay_attempts(id,run_id,original_id,queue_ms)
SELECT %s,budget.id,seen.original_id,%s FROM budget CROSS JOIN seen RETURNING id
"""
_CONFIRM = _BINDINGS + """
SELECT 1 FROM replay_runs r JOIN replay_attempts a ON r.id=a.run_id
WHERE r.id=%s AND a.id=%s AND a.original_id=%s AND r.source_id=%s
AND r.sandbox_id=%s AND r.revision=%s AND r.route_key=%s AND r.dataset=%s
AND r.fixture_pid=%s AND r.stopped IS NULL AND r.expires>clock_timestamp()
AND a.finished IS NULL AND (SELECT count(*) FROM bindings)=2
"""


class Ledger:
    def __init__(self, engine, grant, settings, policy, schema, timeout):
        self.engine, self.grant, self.settings = engine, grant, settings
        self.policy, self.schema, self.timeout = policy, schema, timeout
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="echo-db")
        self.conn = None
        self.dead = self.busy = False

    async def call(self, operation, *args):
        require(not self.dead and not self.busy)
        self.busy = True
        try:
            loop = asyncio.get_running_loop()
            async with asyncio.timeout(4 if operation == self.open else self.timeout):
                return await loop.run_in_executor(self.pool, operation, *args)
        except BaseException:
            self.dead = True
            raise
        finally:
            self.busy = False

    def open(self):
        g = self.grant
        # Reuse the supervisor's verified connection creator, never a registry slot.
        self.conn = self.engine.pool.recreate().connect()
        self.db = db = self.conn.driver_connection
        require(db.info.transaction_status == TransactionStatus.IDLE)
        with db.transaction():
            name, schema, revision, host = db.execute(
                "SELECT current_database(), current_schema(), version_num, inet_server_addr()::text "
                "FROM alembic_version").fetchone()
            require(name == "shadowapm_stage3_test" and host == "127.0.0.1/32"
                    and schema == self.schema and schema.startswith("run_")
                    and revision == "e501a170bc01")
            db.execute("SET statement_timeout = '80ms'")
            db.execute("SET lock_timeout = '40ms'")
            self.pins = self._bindings()
            db.execute("UPDATE replay_runs SET stopped=clock_timestamp() "
                       "WHERE stopped IS NULL AND expires<=clock_timestamp()")
            db.execute("INSERT INTO replay_runs "
                       "(id,source_id,sandbox_id,revision,dataset,route_key,fixture_pid,attested,"
                       "expires,remaining) VALUES (%s,%s,%s,%s,%s,%s,%s,true,"
                       "clock_timestamp()+%s*interval '1 second',%s)",
                       (g.run, g.source, g.sandbox, g.revision, g.dataset, g.route_key,
                        g.pid, g.seconds, g.budget))
        # Each subsequent operation is one atomic PostgreSQL statement. In
        # autocommit mode execute waits for the server's transaction completion.
        db.autocommit = True

    def _bindings(self):
        g = self.grant
        g.check(self.policy, self.settings)
        rows = {row[0]: Registration(*row) for row in self.db.execute(
            "SELECT id,environment,base_url,is_active FROM registered_apis "
            "WHERE id IN (%s,%s) FOR SHARE", (g.source, g.sandbox))}
        require(authorize_destination(rows[g.source], self.settings) == self.policy.origin)
        require(rows[g.sandbox] == Registration(g.sandbox, "sandbox", g.url, True))
        return (g.source, rows[g.source].base_url, g.sandbox, g.url)

    def _check_pins(self):
        g = self.grant
        g.check(self.policy, self.settings)
        source = Registration(g.source, "development", self.pins[1], True)
        require(authorize_destination(source, self.settings) == self.policy.origin)
        require((g.source, self.pins[1], g.sandbox, g.url) == self.pins)

    def reserve(self, original, replay, wait):
        g = self.grant
        require(self.db.autocommit and self.db.info.transaction_status == TransactionStatus.IDLE)
        self._check_pins()
        try:
            row = self.db.execute(_RESERVE, self.pins + (
                g.run, g.source, g.sandbox, g.revision, original, replay, wait)).fetchone()
        except UniqueViolation:
            return False
        require(self.db.info.transaction_status == TransactionStatus.IDLE)
        if not row:
            require(self._bindings() == self.pins)
            return False
        return row == (replay,)

    def confirm(self, original, replay, local_port=None):
        g = self.grant
        if local_port is not None:
            verify_owner(g, local_port)
        self._check_pins()
        return bool(self.db.execute(_CONFIRM, self.pins + (
            g.run, replay, original, g.source, g.sandbox, g.revision,
            g.route_key, g.dataset, g.pid)).fetchone())

    def finish(self, replay, outcome, status, elapsed):
        require(self.db.execute(
            "UPDATE replay_attempts SET finished=clock_timestamp(),outcome=%s,status=%s,"
            "transport_ms=%s WHERE id=%s AND run_id=%s AND finished IS NULL",
            (outcome, status, elapsed, replay, self.grant.run)).rowcount == 1)

    def _release(self):
        if self.conn is not None:
            try:
                if not self.dead:
                    with self.db.transaction():
                        self.db.execute("UPDATE replay_runs SET stopped=clock_timestamp() "
                                        "WHERE id=%s", (self.grant.run,))
            finally:
                self.conn.invalidate()
                self.conn.close()

    async def close(self):
        future = self.pool.submit(self._release)
        self.pool.shutdown(wait=False)
        try:
            async with asyncio.timeout(self.timeout):
                await asyncio.shield(asyncio.wrap_future(future))
        finally:
            self.dead = True
