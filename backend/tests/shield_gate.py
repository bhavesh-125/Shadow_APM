"""Explicit Task 4.6 paired development experiment. Prints aggregate rows only."""
import asyncio
import gc
import json
from math import ceil
from statistics import median
from time import perf_counter, process_time
from unittest.mock import patch
from uuid import uuid4
import weakref

import httpx

from backend.app.proxy.forwarder import forward
from backend.app.proxy.observation import Attempt, Observations
from backend.app.proxy.persistence import ObservationWorker
from backend.app.proxy.validation import ValidatedRequest
from backend.app.shield import worker
from backend.app.shield.contracts import Candidate, LIMIT, Object, Sanitized, _encode, fits
from backend.app.shield.policy import Configuration
from backend.app.shield.sanitizer import project, sanitize
from backend.tests.test_observation_worker import registry
from backend.tests.test_shield_json import INTEGER, metadata
from backend.tests.test_shield_policy import policy
from backend.tests.test_shield_worker import Paused, reconcile
from backend.tests.test_stage3_evaluation import working_set_mib


def percentile(values, p=95):
    return sorted(values)[ceil(len(values) * p / 100) - 1] if values else 0


def size(value):
    return len(json.dumps(value, default=_encode, separators=(",", ":")).encode())


def fixture(mode):
    fields, data = {"id": INTEGER}, {"id": 735}
    if mode == "largest":
        fields, data = {}, {}
        # One root, four sections and 123 synthetic string fields.
        for group, count in zip("abcd", (32, 32, 32, 27)):
            keys = [f"contact_{i:02d}".ljust(64, "x") for i in range(count)]
            fields[group] = {"object": {key: {"replace": "email"} for key in keys}}
            data[group] = dict.fromkeys(keys, "x" * 440)
    active = policy(fields)
    raw = json.dumps(data, separators=(",", ":")).encode()
    if mode in ("largest", "boundary"):
        raw = raw.ljust(LIMIT)
    assert len(raw) <= LIMIT
    return active, raw


def boundary(kind, meta):
    empty = kind(meta, Object((("padding", ""),)))
    result = kind(meta, Object((("padding", "x" * (LIMIT - size(empty))),)))
    assert size(result) == LIMIT
    return result


async def trial(mode, enabled, telemetry):
    active, raw = fixture(mode)
    meta = metadata(active)
    valid = project(active, meta, raw)
    encoded = size(valid)
    artificial = [boundary(kind, meta) for kind in (Candidate, Sanitized)]
    service_type = Paused if mode == "paused" else worker.ShieldWorker
    service = service_type(Configuration("enabled", (active,))) if enabled else None
    latencies, lag, projections, sanitizations, submission = [], [], [], [], []
    memory, refs = [], []
    observed = Observations(telemetry.submit)
    target = ValidatedRequest(7, "/bookings", "/bookings", {}, "POST", raw)
    sends = 0

    async def send(request):
        nonlocal sends
        sends += 1
        assert request.content == raw
        await asyncio.sleep(0.008)
        return httpx.Response(200, stream=httpx.ByteStream(b"ok"))

    transport = httpx.MockTransport(send)

    def timed(policy, candidate):
        start = perf_counter()
        try:
            if mode == "failure":
                raise ValueError()
            return sanitize(policy, candidate)
        finally:
            sanitizations.append((perf_counter() - start) * 1000)

    async def probe():
        while True:
            start = perf_counter()
            await asyncio.sleep(0.005)
            lag.append((perf_counter() - start) * 1000 - 5)
            memory.append(working_set_mib())

    async def client(index, count):
        for i in range(count):
            start = perf_counter()
            correlation = uuid4()
            attempt = Attempt(observed, target, correlation)
            outbound = httpx.Request("POST", "http://127.0.0.1:9001/bookings", content=raw)
            if service:
                begin = perf_counter()
                candidate = project(active, metadata(active), raw)
                if mode == "boundary":
                    for envelope in artificial:
                        assert fits(envelope)
                projections.append((perf_counter() - begin) * 1000)
                refs.append(weakref.ref(candidate))
                burst = 52 if mode == "saturated" and index == 0 and i % 5 == 0 else 1
                for _ in range(burst):
                    begin = perf_counter()
                    service.submit(candidate)
                    submission.append((perf_counter() - begin) * 1000)
                del candidate
            response = await forward(transport, outbound, attempt, 10)
            assert response.status_code == 200 and response.body == b"ok"
            assert observed.latest.correlation_id == correlation
            latencies.append((perf_counter() - start) * 1000)

    async def cycle(count):
        if enabled and mode == "paused":
            service.release.clear()
        monitor = asyncio.create_task(probe())
        start, cpu = perf_counter(), process_time()
        try:
            await asyncio.gather(*(client(i, count) for i in range(4)))
            elapsed = perf_counter() - start
            if service:
                if mode == "paused":
                    service.release.set()
                await service.queue.join()
                reconcile(service)
            cpu_elapsed = process_time() - cpu
            duration = perf_counter() - start
        finally:
            monitor.cancel()
            await asyncio.gather(monitor, return_exceptions=True)
        await telemetry.queue.join()
        await asyncio.sleep(0.05)
        gc.collect()
        assert not any(ref() is not None for ref in refs)
        refs.clear()
        return elapsed, cpu_elapsed, duration

    try:
        with patch.object(worker, "sanitize", timed):
            await cycle(5)
            for samples in (latencies, lag, projections, sanitizations, submission, memory):
                samples.clear()
            initial = working_set_mib()
            telemetry.counts["peak_depth"] = 0
            saved = telemetry.counts.copy()
            if service:
                service.counts.clear()
            retained = []
            elapsed = cpu = duration = 0
            for _ in range(5):
                seconds, consumed, wall = await cycle(50)
                elapsed += seconds
                cpu += consumed
                duration += wall
                retained.append(working_set_mib())
            assert sends == observed.counts["observed"] == 1020
            delivery = telemetry.counts - saved
            assert delivery["persisted"] + delivery["dropped_full"] == 1000
            counts = service.counts if service else {}
            if service:
                terminal = "sanitizer_failure" if mode == "failure" else "success"
                assert counts[terminal] == counts["accepted"] > 0
                if mode in ("paused", "saturated"):
                    assert counts["full"] > 0
            return dict(median=median(latencies), p95=percentile(latencies), worst=max(latencies),
                        rps=1000 / elapsed, lag95=percentile(lag), lag99=percentile(lag, 99),
                        lagMax=max(lag), project95=percentile(projections),
                        sanitize95=percentile(sanitizations), submit95=percentile(submission),
                        cpu=100 * cpu / duration, peak=max(memory), initial=initial,
                        settled=retained, growth=retained[-1] - initial, bytes=encoded,
                        writerPeak=delivery["peak_depth"], writerWait=delivery["queue_wait_ms"],
                        writerTime=delivery["persisted_ms"],
                        persisted=delivery["persisted"], telemetryDrops=delivery["dropped_full"],
                        counts=dict(counts))
    finally:
        if service:
            await service.stop()


def test_gate(registry, writer_engine):
    async def run():
        telemetry = ObservationWorker(writer_engine, ("/bookings",))
        try:
            for mode in ("normal", "largest", "boundary", "saturated", "paused", "failure"):
                for number in range(1, 6):
                    pair = {}
                    for enabled in ((False, True) if number % 2 else (True, False)):
                        pair["on" if enabled else "off"] = await trial(mode, enabled, telemetry)
                    print("PAIR", mode, number, json.dumps(pair), flush=True)
        finally:
            await telemetry.stop()

    asyncio.run(run())
