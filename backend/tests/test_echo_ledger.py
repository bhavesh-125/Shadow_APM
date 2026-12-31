import asyncio
import json
import os
from threading import Event
from time import perf_counter, process_time
from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError

from backend.app.echo.contracts import parse
from backend.app.echo.ledger import Ledger
from backend.app.shield.policy import configure
from backend.tests.stage3_cluster import migrate
from backend.tests.test_shield_policy import config, spec


def manifest(**kwargs):
    return json.dumps(dict(run=str(uuid4()), source=7, sandbox=8, port=9002, base="",
                           template="/movies", path="/movies", revision=1, dataset="fixture",
                           route_key="listing", seconds=900, budget=5000, pid=os.getpid(),
                           synthetic=True, safe_read=True, egress_restricted=True) | kwargs)


def seed(engine):
    with engine.begin() as c:
        c.exec_driver_sql("INSERT INTO registered_apis(id,name,base_url,environment) VALUES "
                          "(7,'Original','http://127.0.0.1:9001','development'),"
                          "(8,'Sandbox','http://127.0.0.1:9002','sandbox')")
        return c.exec_driver_sql("SELECT current_schema()").scalar_one()


def binding(raw):
    settings = config(json.dumps([spec()]))
    g, p = parse(raw, configure(settings).policies, settings)
    return g, settings, p


@pytest.mark.parametrize("bad", [dict(source=True), dict(source=8), dict(template="/health"),
    dict(sandbox=7), dict(revision=2), dict(port=9001), dict(port=9102), dict(port=5432),
    dict(safe_read=False), dict(synthetic=1), dict(egress_restricted=False), dict(path="//evil"),
    dict(path="/a/../b"), dict(path="/a%2fb"), dict(path="/a?x"), dict(path="/a#x"),
    dict(path="http://127.0.0.1:9002"), dict(dataset="a@b"), dict(budget=5001), dict(seconds=901),
    dict(extra=0)])
def test_deny(bad):
    with pytest.raises(Exception):
        binding(manifest(**bad))


def test_invalid_grant():
    for raw in ("", "{", "x"*16385, '{"source":7,' + manifest()[1:]):
        with pytest.raises(Exception):
            binding(raw)


def test_rehearsal(isolated_pg):
    migrate(isolated_pg, "head")
    migrate(isolated_pg, "c728c4191c0a", downgrade=True)
    migrate(isolated_pg, "head")
    seed(isolated_pg)
    with pytest.raises(DBAPIError):
        migrate(isolated_pg, "c728c4191c0a", downgrade=True)


def test_atomic(stage3_db):
    schema = seed(stage3_db)
    args = binding(manifest(budget=2))

    async def run():
        first, other = [Ledger(stage3_db, *args, schema, 1) for _ in range(2)]
        await first.call(first.open)
        # Independent connection contending for the same grant.
        def attach():
            other.conn = stage3_db.raw_connection()
            other.db = other.conn.driver_connection
            other.db.autocommit = True
            other.pins = other._bindings()

        await other.call(attach)
        uid = uuid4()
        try:
            assert sorted(await asyncio.gather(*(
                db.call(db.reserve, uid, uuid4(), 0) for db in (first, other)))) == [False, True]
            assert await first.call(first.reserve, uuid4(), uuid4(), 0)
            assert not await first.call(first.reserve, uuid4(), uuid4(), 0)
        finally:
            await other.close()
            await first.close()
        with stage3_db.begin() as c:
            assert c.exec_driver_sql("SELECT count(*) FROM replay_attempts "
                                     "WHERE outcome='unknown'").scalar_one() == 2
            assert c.exec_driver_sql("SELECT remaining FROM replay_runs").scalar_one() == 0
            c.exec_driver_sql("DELETE FROM replay_attempts")
        new = Ledger(stage3_db, *binding(manifest()), schema, 1)
        await new.call(new.open)
        assert not await new.call(new.reserve, uid, uuid4(), 0)
        await new.close()

    asyncio.run(run())


def test_profile(stage3_db):
    schema = seed(stage3_db)
    n = 250 if os.getenv("ECHO_BENCH") else 5

    async def run():
        lane = Ledger(stage3_db, *binding(manifest()), schema, 1)
        start = perf_counter()
        await lane.call(lane.open)
        print("OPEN_MS", round(1000*(perf_counter()-start), 3))
        try:
            samples = [[], [], []]
            cpu = process_time()
            for i in range(n):
                uid, rid = uuid4(), uuid4()
                for j, (fn, args) in enumerate(((lane.reserve, (uid, rid, 0)),
                                                (lane.confirm, (uid, rid)),
                                                (lane.finish, (rid, "response", 200, 3)))):
                    start = perf_counter()
                    result = await lane.call(fn, *args)
                    assert j == 2 or result is True
                    samples[j].append(round(1000*(perf_counter()-start), 4))
            print("LEDGER_CPU_MS_PER_TRIPLET", round(1000*(process_time()-cpu)/n, 4))
            for name, times in zip(("reserve", "confirm", "finish"), samples):
                print(name, len(times), sorted(times)[int(n*.95)], max(times))
        finally:
            await lane.close()

    asyncio.run(run())


def test_contention(stage3_db):
    schema = seed(stage3_db)

    async def run():
        db = Ledger(stage3_db, *binding(manifest()), schema, 1)
        await db.call(db.open)
        try:
            with stage3_db.begin() as conn:
                conn.exec_driver_sql("SELECT * FROM replay_runs FOR UPDATE")
                start = perf_counter()
                with pytest.raises(Exception):
                    await db.call(db.reserve, uuid4(), uuid4(), 0)
                print("LOCK_MS", round((perf_counter()-start)*1000, 3))
                assert db.dead
        finally:
            await db.close()

    asyncio.run(run())


def test_cancelled_lane_never_reused():
    async def run():
        db = Ledger(None, *binding(manifest()), "", 1)
        release = Event()
        task = asyncio.create_task(db.call(release.wait, 1))
        await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(ValueError):
            await db.call(lambda: None)
        release.set()
        await db.close()

    asyncio.run(run())
