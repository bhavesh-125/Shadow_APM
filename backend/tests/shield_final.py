"""Opt-in Task 4.9C evaluation with aggregate-only diagnostics.

PYTEST_DONT_REWRITE
"""
import asyncio
from collections import Counter
from contextlib import contextmanager
import json
from math import ceil
from pathlib import Path
from statistics import median
import subprocess
from time import perf_counter
from timeit import repeat
from uuid import uuid4

import httpx

from backend.app.routers import proxy
from backend.app.shield import contracts, worker
from backend.app.shield.policy import configure
from backend.app.shield.projection import project_metadata
from backend.app.shield.sanitizer import project_validated, sanitize
from backend.tests import shield_evaluation as original
from backend.tests import shield_measurement as diagnostic
from backend.tests.shield_evaluation import emit
from backend.tests.shield_gate import percentile
from backend.tests.test_observation_worker import registry
from backend.tests.test_proxy_live import DEMO, ORIGIN
from backend.tests.test_shield_policy import config, spec


async def workload():
    demo = Path(DEMO)
    plan = json.loads(subprocess.check_output([
        demo / ".venv/Scripts/python.exe", "-B", "-c",
        "import json; from scripts.traffic import build_plan; "
        "print(json.dumps(build_plan(17,56,read_only=True)))",
    ], cwd=demo))
    assert len(plan) == 56 and all(method == "GET" for method, _ in plan)
    paths = [path for _, path in plan]
    reference = {}
    async with httpx.AsyncClient(trust_env=False) as client:
        for path in sorted(set(paths)):
            reply = await client.get(ORIGIN + path)
            assert reply.status_code == 200
            reference[path] = reply.content, reply.headers["content-type"]
    return dict(paths=paths, reference=reference)


def test_cost(monkeypatch):
    cfg = configure(config(json.dumps([spec(template="/movies/{movie_id}")])))
    policy, = cfg.policies
    meta = project_metadata(policy, policy.route, policy.origin, uuid4(), "/movies/1", ())
    candidate = project_validated(policy, meta, None, 0)

    def chain():
        item = project_validated(policy, meta, None, 0)
        assert worker.validate_candidate(policy, item) is item
        assert type(sanitize(policy, item)) is contracts.Sanitized

    calls = 0
    fits = contracts.fits

    def count(item):
        nonlocal calls
        calls += 1
        return fits(item)

    with monkeypatch.context() as patch:
        patch.setattr(contracts, "fits", count)
        chain()

    async def sample():
        service = worker.ShieldWorker(cfg)
        sleeps = []
        sleep = asyncio.sleep

        async def observe(delay):
            start = perf_counter()
            await sleep(delay)
            if asyncio.current_task() is service.task:
                sleeps.append((perf_counter() - start) * 1e6)

        try:
            with monkeypatch.context() as patch:
                patch.setattr(asyncio, "sleep", observe)
                for _ in range(500):
                    service.submit(candidate)
                    await service.queue.join()
                    await sleep(0)
            assert service.counts["success"] == 500
            return len(sleeps), sum(sleeps)
        finally:
            await service.stop()

    emit("COST", calls=calls, chain_us=[v * 1000 for v in repeat(chain, number=1000, repeat=5)],
         fits_us=[v * 1000 for v in repeat(lambda: fits(candidate), number=1000, repeat=5)],
         yields=asyncio.run(sample()))


@contextmanager
def attribution(patch):
    client, transport, lookup = [], [], []

    def wrap(owner, method, samples, upstream=False):
        call = getattr(owner, method)

        async def timed(*args, **kwargs):
            if upstream and args[1].url.port != 9001:
                return await call(*args, **kwargs)
            start = perf_counter()
            result = await call(*args, **kwargs)
            samples.append((perf_counter() - start) * 1000)
            return result

        patch.setattr(owner, method, timed)

    wrap(httpx.AsyncClient, "get", client)
    wrap(httpx.AsyncHTTPTransport, "handle_async_request", transport, True)
    wrap(proxy, "lookup_registration", lookup)
    result = {}
    yield result
    assert len(client) == len(transport) == len(lookup) == 56
    triples = list(zip(client[8:], transport[8:], lookup[8:]))
    total, upstream, registry_ms = sorted(triples)[ceil(.95 * len(triples)) - 1]
    result.update(total=total, upstream=upstream, registry=registry_ms,
                  residual=total - upstream - registry_ms, upstream95=percentile(transport[8:]),
                  registry95=percentile(lookup[8:]))


def test_attribution(registry, writer_engine, monkeypatch):
    async def run():
        live = await workload()
        for trial in range(1, 6):
            for enabled in ([False, True] if trial % 2 else [True, False]):
                mode = "delayed" if enabled else "off"
                for variant in (["ref", "split"] if (trial + enabled) % 2 else ["split", "ref"]):
                    harness = original if variant == "ref" else diagnostic
                    with monkeypatch.context() as patch, attribution(patch) as cost:
                        row = await harness.arm(patch, registry, writer_engine, mode, enabled, **live)
                    assert row["writer"]["persisted"] == row["sends"] == 48
                    if enabled:
                        assert row["shield"]["success"] == 48
                    emit("ATTR", trial=trial, mode=mode, variant=variant, cost=cost,
                         p95=row["p95"], lag=row["lag95"], phases=row.get("phases"),
                         prep=row["project95"], sanitize=row["sanitize95"])
    asyncio.run(run())

def test_complete_matrix(registry, writer_engine, monkeypatch):
    """Collect each planned block once. Flag recurrence after the whole batch."""
    totals = {}
    delivery_failures = []

    async def measure(group, trial, mode, enabled, **kwargs):
        with monkeypatch.context() as patch:
            row = await original.arm(patch, registry, writer_engine, mode, enabled, **kwargs)
        emit("FINAL", group=group, trial=trial, mode=mode, enabled=enabled, **row)
        if (group == "get" or group == "privacy") and row["writer"].get("dropped_full"):
            delivery_failures.append((group, trial, mode))
        if enabled and group != "privacy":
            counts = row["shield"]
            assert counts["attempted"] == row["n"] + (8 if group == "get" and mode == "saturated" else 0)
            assert counts["accepted"] + counts.get("full", 0) == counts["attempted"]
            assert counts["outstanding"] == 0
        return row

    def compare(group, trial, mode, off, on):
        hits = original.breaches(off, on)
        totals.setdefault(group + "_" + mode, Counter()).update(hits)
        emit("FLAGS", group=group, trial=trial, mode=mode, hits=hits)

    async def run():
        await measure("privacy", 0, "privacy", True)
        live = await workload()
        modes = ["off", "normal", "delayed", "saturated", "failure"]
        for index in range(5):
            rows = {}
            for mode in modes[index:] + modes[:index]:
                rows[mode] = await measure("get", index + 1, mode, mode != "off", **live)
            for mode in modes[1:]:
                compare("get", index + 1, mode, rows["off"], rows[mode])
        for trial in range(1, 6):
            for mode in ("normal", "largest", "boundary", "saturated", "delayed", "failure"):
                pair = {}
                for enabled in ([False, True] if trial % 2 else [True, False]):
                    pair[enabled] = await measure("stress", trial, mode, enabled)
                compare("stress", trial, mode, pair[False], pair[True])

    asyncio.run(run())
    recurring = {key: [metric for metric, n in counts.items() if n >= 3]
                 for key, counts in totals.items()}
    emit("DECISION", recurring=recurring, delivery=delivery_failures)
    assert not delivery_failures and not any(recurring.values()), "architecture review required"
