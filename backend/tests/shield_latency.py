"""Explicit Task 4.9D attribution. Only numeric aggregates leave each arm.

PYTEST_DONT_REWRITE
"""
import asyncio
from collections import Counter
from contextvars import ContextVar
from math import ceil
from statistics import fmean
from time import perf_counter as clock
from uuid import UUID

import httpx

from backend.app.proxy import forwarder, policy
from backend.app.routers import proxy
from backend.app.shield.worker import ShieldWorker
from backend.tests import shield_evaluation as reference
from backend.tests import shield_measurement as measured
from backend.tests.shield_evaluation import emit
from backend.tests.shield_final import workload
from backend.tests.shield_gate import percentile
from backend.tests.test_observation_worker import registry


STAGES = ("ingress", "validation", "dispatch_db", "read_db", "resume_db",
          "binding", "prepare", "dispatch", "submit", "transport", "buffer",
          "observation", "cleanup", "egress")


def attach(patch, live, enabled):
    """Correlate by generated UUID. AnyIO copies the context into its registry worker."""
    current = ContextVar("latency_row")
    records, completed = {}, []
    acquire = proxy.validate_request
    get = httpx.AsyncClient.get if live else httpx.AsyncClient.post
    process = ShieldWorker._process
    finish = ShieldWorker._finish
    active = None

    async def client(*args, **kwargs):
        begin = clock()
        response = await get(*args, **kwargs)
        end = clock()
        uid = UUID(response.headers["x-correlation-id"])
        row = records[uid]
        row[0], row[14] = begin, end
        completed.append(row)
        return response

    async def validate(*args, **kwargs):
        start = clock()
        uid = args[2]
        assert uid not in records
        row = records[uid] = [0.0] * 20
        current.set(row)
        row[1] = start
        return await acquire(*args, **kwargs)

    def stamp(module, method, begin=None, end=None, sync=False):
        original = getattr(module, method)

        def before():
            row = current.get()
            if begin is not None:
                row[begin] = clock()
            return row

        def after(row):
            if end is not None:
                row[end] = clock()

        async def timed(*args, **kwargs):
            row = before()
            result = await original(*args, **kwargs)
            after(row)
            return result

        def immediate(*args, **kwargs):
            row = before()
            result = original(*args, **kwargs)
            after(row)
            return result

        patch.setattr(module, method, immediate if sync else timed)

    async def consume(self, queued, candidate):
        nonlocal active
        active = records[candidate.metadata.correlation]
        active[15] = clock()
        return await process(self, queued, candidate)

    def terminal(self, outcome):
        nonlocal active
        finish(self, outcome)
        active[16] = clock()
        active = None

    enqueue = proxy.ObservationWorker.submit
    write = proxy.ObservationWorker._write

    def offer(self, event):
        row = records[event.correlation_id]
        row[17] = self.queue.qsize()
        row[18] = clock()
        enqueue(self, event)

    def persist(self, event):
        records[event.correlation_id][19] = clock()
        return write(self, event)

    patch.setattr(httpx.AsyncClient, "get" if live else "post", client)
    patch.setattr(proxy, "validate_request", validate)
    stamp(proxy, "lookup_registration", 2, 5)
    stamp(policy, "_read_registration", 3, 4, sync=True)
    stamp(proxy, "_prepare", 6, 7, sync=True)
    stamp(proxy.Attempt, "start", 8, None if enabled else 9, sync=True)
    stamp(forwarder, "_submit", end=9, sync=True)
    stamp(forwarder, "_buffer", 10)
    stamp(proxy.Attempt, "finish", 11, 12, sync=True)
    stamp(proxy, "_send", end=13)
    patch.setattr(ShieldWorker, "_process", consume)
    patch.setattr(ShieldWorker, "_finish", terminal)
    patch.setattr(proxy.ObservationWorker, "submit", offer)
    patch.setattr(proxy.ObservationWorker, "_write", persist)
    return completed


def summarize(rows, live, enabled):
    warm = 8 if live else 20
    assert len(rows) == warm + (48 if live else 1000)
    samples = sorted(rows[warm:], key=lambda r: r[14] - r[0])
    assert all(r[0] > 0 and r[:15] == sorted(r[:15]) and r[18] > 0 for r in samples)
    if enabled:
        assert all(r[16] >= r[15] >= r[9] for r in samples)
    else:
        assert all(r[15] == r[16] == 0 for r in samples)

    def components(group):
        stages = [1000 * fmean(r[i + 1] - r[i] for r in group) for i in range(14)]
        elapsed = 1000 * fmean(r[14] - r[0] for r in group)
        assert abs(sum(stages) - elapsed) < 1e-6
        return dict(total=elapsed, **dict(zip(STAGES, stages)))

    def us(r):
        return (r[16] - r[15]) * 1e6

    rank = ceil(0.95 * len(samples)) - 1
    tail = samples[-ceil(len(samples) * 0.05):]
    waits = [1000 * (r[19] - r[18]) for r in samples if r[19]]
    return dict(ranked=components([samples[rank]]), tail=components(tail),
                mean=components(samples), tail_n=len(tail),
                late=sum(r[16] > r[14] for r in samples),
                in_transport=sum(r[9] <= r[16] <= r[10] for r in samples),
                writer95=percentile(waits), written=len(waits),
                writer_after=sum(r[19] > r[14] for r in samples),
                depth=fmean(r[17] for r in samples), tail_depth=fmean(r[17] for r in tail),
                wait95=percentile([1000 * (r[15] - r[9]) for r in samples]) if enabled else 0,
                process95_us=percentile([us(r) for r in samples]),
                process_max_us=max(us(r) for r in samples))


def test_latency(registry, writer_engine, monkeypatch):
    async def run():
        live_plan = await workload()
        for live, fault in [(True, "delayed"), (False, "failure")]:
            blocks = [["base", "reference"], ["off", "fault"], ["normal"]]
            counts = {}
            pairs = [("base", "reference"), ("off", "fault"), ("normal", "fault"),
                     ("base", "off"), ("reference", "fault")]
            for trial in range(1, 6):
                results = {}
                offset = (trial - 1) % len(blocks)
                for block in blocks[offset:] + blocks[:offset]:
                    for name in block if trial % 2 else reversed(block):
                        enabled = name not in ("base", "off")
                        detail = name not in ("base", "reference")
                        mode = "normal" if name == "normal" else fault
                        harness = measured if detail else reference
                        with monkeypatch.context() as patch:
                            if detail:
                                records = attach(patch, live, enabled)
                            result = await harness.arm(patch, registry, writer_engine, mode, enabled,
                                                       **(live_plan if live else {}))
                        if live:
                            assert result["writer"]["persisted"] == 48
                        if enabled:
                            outcome = "sanitizer_failure" if mode == "failure" else "success"
                            assert result["shield"][outcome] == result["n"]
                        if detail:
                            stats = summarize(records, live, enabled)
                            assert stats["written"] == result["writer"]["persisted"]
                            result["detail"] = stats
                        results[name] = result
                        emit("ARM", condition=fault, trial=trial, name=name, **result)
                for before, after in pairs:
                    hits = reference.breaches(results[before], results[after])
                    counts.setdefault(after + "-" + before, Counter()).update(hits)
                    emit("PAIR", condition=fault, trial=trial, before=before, after=after, hits=hits)
            emit("REVIEW", condition=fault, recurring={
                key: [k for k, n in c.items() if n >= 3] for key, c in counts.items()
            })

    asyncio.run(run())
