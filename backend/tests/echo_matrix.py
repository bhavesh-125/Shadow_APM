"""Opt-in Stage 5 evaluation. Print only aggregate metrics.

PYTEST_DONT_REWRITE
"""
import asyncio
import gc
import json
from collections import Counter
from statistics import median
from time import perf_counter, process_time
from uuid import UUID

import httpx
from sqlalchemy import select

from backend.app.models import TelemetryMetric
from backend.app.routers import proxy
from backend.app.shield import worker
from backend.tests.shield_gate import percentile
from backend.tests.test_echo import OK, PATH, environment, fixture, register
from backend.tests.test_stage3_evaluation import working_set_mib


MODES = ["A", "B", "normal", "slow", "failed", "saturated", "stale",
         "unauthorized", "hostile", "audit", "pressure", "A_pressure", "B_pressure"]


def emit(label, **values):
    print(label, json.dumps(values), flush=True)


async def arm(engine, writer, patch, mode, schema):
    copies, latency, lag, combined, memory, steps, preparation, sanitation = ([] for _ in range(8))
    seen, sent = set(), set()
    barrier = asyncio.Event()
    barrier.set()
    measure = False

    async def respond():
        if measure and mode == "slow":
            await asyncio.sleep(.15)
        if measure and mode == "failed":
            return b""
        if measure and mode == "hostile":
            return b"HTTP/1.1 200 OK\r\nContent-Length: 65537\r\n\r\n"
        return OK

    async def original(request):
        uid = UUID(request.headers["x-correlation-id"])
        assert uid not in sent and request.method == "GET" and not request.content
        assert request.url.raw_path == b"/catalog/items/654321"
        sent.add(uid)
        await asyncio.sleep(.008)
        return httpx.Response(200, headers={"etag": "fixed"}, stream=httpx.ByteStream(b"ok"))

    def timed(fn, samples):
        def wrapped(*args):
            start = perf_counter()
            try:
                return fn(*args)
            finally:
                samples.append((perf_counter()-start)*1000)
        return wrapped

    async def probe():
        while True:
            start = perf_counter()
            await asyncio.sleep(.005)
            lag.append(1000*(perf_counter()-start)-5)
            memory.append(working_set_mib())

    state_code = mode[0] if mode[0] in ("A", "B") else "C"
    async with fixture(9337, copies, respond), environment(
            engine, writer, patch, schema, arm=state_code) as (client, state):
        echo, shield, writer_task = state.echo, state.shield, state.worker
        patch.setattr(state.transport, "handle_async_request", original)
        patch.setattr(proxy, "_prepare", timed(proxy._prepare, preparation))
        patch.setattr(worker, "sanitize", timed(worker.sanitize, sanitation))
        if echo:
            patch.setattr(echo, "step", timed(echo.step, steps))
            process = echo.process

            async def held(job):
                if measure and mode == "stale" and not barrier.is_set():
                    await asyncio.sleep(2.1)
                    barrier.set()
                if measure and mode in ("saturated", "pressure"):
                    await barrier.wait()
                await process(job)
            patch.setattr(echo, "process", held)

        async def client_loop(count):
            for _ in range(count):
                start = perf_counter()
                reply = await client.get(PATH)
                latency.append(1000*(perf_counter()-start))
                uid = UUID(reply.headers["x-correlation-id"])
                assert uid not in seen and uid in sent
                assert reply.status_code == 200 and reply.content == b"ok" and reply.headers["etag"] == "fixed"
                seen.add(uid)

        async def cycle(n):
            if measure:
                barrier.clear()
            i = len(lag)
            monitor = asyncio.create_task(probe())
            start, cpu = perf_counter(), process_time()
            try:
                await asyncio.gather(*(client_loop(n//4) for _ in range(4)))
                elapsed = perf_counter()-start
                if mode != "stale":
                    barrier.set()
                if shield:
                    await asyncio.wait_for(shield.queue.join(), 10)
                first = perf_counter()-start, process_time()-cpu
                combined.extend(lag[i:])
                if echo:
                    await asyncio.wait_for(echo.queue.join(), 10)
                second = perf_counter()-start, process_time()-cpu
            finally:
                barrier.set()
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)
            await asyncio.wait_for(writer_task.queue.join(), 15)
            await asyncio.sleep(.05)
            gc.collect()
            return elapsed, *first, *second

        await cycle(20)
        await asyncio.sleep(.12)
        for values in (copies, latency, lag, combined, memory, steps, preparation, sanitation,
                       sent, seen, writer_task.counts, state.observations.counts):
            values.clear()
        if shield:
            shield.counts.clear()
        if echo:
            echo.counts.clear()
            echo.maximum_ms = 0
        if mode == "audit":
            def uncertain(*args):
                raise OSError("fixture")
            patch.setattr(echo.db, "reserve", uncertain)
        if mode == "unauthorized":
            with engine.begin() as db:
                db.exec_driver_sql("UPDATE registered_apis SET is_active=false WHERE id=10")
        if mode.endswith("pressure"):
            consume = shield._process if shield else None
            write = writer_task._write

            async def delayed(*args):
                await asyncio.sleep(.012)
                return await consume(*args)

            def slower(item):
                import time
                time.sleep(.002)
                return write(item)
            if shield:
                patch.setattr(shield, "_process", delayed)
            patch.setattr(writer_task, "_write", slower)
        measure = True
        initial = working_set_mib()
        settled, periods = [], []
        for _ in range(5):
            periods.append(await cycle(200))
            settled.append(working_set_mib())
        elapsed, t1, cpu1, t2, cpu2 = map(sum, zip(*periods))
        w, s, e = writer_task.counts, shield.counts if shield else Counter(), echo.counts if echo else Counter()
        assert sent == seen and len(seen) == 1000 == w["attempted"] == state.observations.counts["observed"]
        assert w["persisted"] == w["enqueued"] == w["dequeued"] == 1000-w["dropped_full"]
        with engine.connect() as db:
            saved = db.scalars(select(TelemetryMetric.correlation_id).where(
                TelemetryMetric.correlation_id.in_(seen))).all()
            assert len(set(saved)) == len(saved) == w["persisted"]
            audits = db.exec_driver_sql("SELECT original_id,outcome,status FROM replay_attempts").all()
            records = {u: (outcome, status) for u, outcome, status in audits if u in seen}
        ids = [UUID(req.split(b"X-Correlation-ID: ")[1].split(b"\r")[0].decode()) for req in copies]
        assert all(req.startswith(b"GET /fixture/items/7 HTTP/1.1") and b"654321" not in req for req in copies)
        assert len(set(ids)) == len(ids) == e["dispatch"] and set(ids) <= records.keys()
        if shield:
            assert s["attempted"] == 1000 and s["outstanding"] == 0
            assert s["accepted"] == s["success"] + s["stale"]
        if echo:
            assert e["allocated"] == e["enqueued"]+e["full"]+e["aborted"]+e["missing"]+len(echo.slots)
            assert e["enqueued"] == sum(e[k] for k in ("rate","denied","unknown","failed",
                                                       "discard","response","reservation_denied"))
            assert e["reserved"] == len(records) and e["peak"] <= 16
            if mode in ("unauthorized", "audit"):
                assert not ids and e["audit_stop"] == 1
            else:
                assert not e["audit_stop"]
            if mode in ("saturated", "pressure"):
                assert e["full"]
            if mode == "stale":
                assert e["denied"]
            if mode in ("normal", "slow", "hostile", "failed"):
                assert ids
                expected = ("unknown", None) if mode in ("failed", "hostile") else ("response", 200)
                assert all(records[uid] == expected for uid in ids)
        return dict(n=len(latency), median=median(latency), p95=percentile(latency),
                    worst=max(latency), rps=len(latency)/elapsed, cpu=cpu1/t1*100,
                    drain_cpu=cpu2/t2*100, lag=percentile(combined), lag99=percentile(combined, 99),
                    lag_max=max(combined), drain=percentile(lag), drain99=percentile(lag, 99),
                    drain_max=max(lag), initial=initial, settled=settled, peak=max(memory),
                    growth=settled[-1]-initial, prepare=percentile(preparation),
                    sanitize=percentile(sanitation) if sanitation else 0,
                    step=percentile(steps) if steps else 0, worst_step=max(steps, default=0),
                    loss=w["dropped_full"]/10, writer=dict(w), shield=dict(s), echo=dict(e))

def compare(off, on):
    def delta(k):
        return on[k]-off[k]

    conditions = {k: delta(k) >= 2 for k in ("lag", "drain")}
    conditions.update({k: delta(k) >= 15 for k in ("cpu", "drain_cpu")})
    conditions.update({k: on[k] > 2 for k in ("prepare", "sanitize", "step")})
    conditions.update(median=delta("median") >= max(1, off["median"]*.1),
                      p95=delta("p95") >= max(2, off["p95"]*.15),
                      peak=delta("peak") >= 32, growth=on["growth"] > 5, loss=delta("loss") > 1)
    return [key for key, hit in conditions.items() if hit]


def test_matrix(stage3_db, writer_engine, monkeypatch):
    schema = register(stage3_db)
    flags = {}
    hard = []

    async def run():
        for trial in range(5):
            start = trial*3 % len(MODES)
            order = MODES[start:]+MODES[:start]
            if trial % 2:
                order.reverse()
            rows = {}
            for mode in order:
                with monkeypatch.context() as patch:
                    row = await arm(stage3_db, writer_engine, patch, mode, schema)
                emit("ARM", trial=trial+1, mode=mode, **row)
                rows[mode] = row
                if row["worst_step"] > 10 or row["echo"].get("overrun"):
                    hard.append((trial+1, mode, "sync"))
                if mode in ("A", "B", "normal") and row["loss"]:
                    hard.append((trial+1, mode, "delivery"))
                # A quarantined lane deliberately leaves its run fenced. The
                # isolated supervisor closes that lease only after arm shutdown.
                with stage3_db.begin() as conn:
                    conn.exec_driver_sql("UPDATE replay_runs SET stopped=clock_timestamp() "
                                         "WHERE stopped IS NULL")
                    conn.exec_driver_sql("UPDATE registered_apis SET is_active=true WHERE id=10")
            for mode in MODES:
                if mode.startswith(("A", "B")):
                    continue
                for base in ("A", "B"):
                    control = base + ("_pressure" if mode == "pressure" else "")
                    hits = compare(rows[control], rows[mode])
                    flags.setdefault(mode+"-"+base, Counter()).update(hits)
                    emit("FLAGS", trial=trial+1, mode=mode, control=control, hits=hits)
    asyncio.run(run())
    recurring = {k: [m for m,n in values.items() if n>=3] for k, values in flags.items()}
    emit("GATES", recurring=recurring, hard=hard)
    assert not hard and not any(recurring.values())
