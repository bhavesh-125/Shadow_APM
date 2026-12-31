"""Integrated failure and memory checks with controlled synthetic transports.

PYTEST_DONT_REWRITE
"""
import asyncio
import gc
import json
import sys
import weakref
from time import perf_counter

import httpx
import pytest
from sqlalchemy import event
from starlette.requests import Request

from backend.app.routers import proxy
from backend.app.shield import worker
from backend.app.shield.contracts import LIMIT, Marker, Object
from backend.tests.test_observation_worker import registry
from backend.tests.test_shield_integration import BODY, GET, JSON, POST, RULES, harness
from backend.tests.test_shield_policy import config
from backend.tests.test_shield_worker import Paused, reconcile
from backend.tests.test_stage3_evaluation import working_set_mib


def check_delivery(state):
    reconcile(state.shield)
    stats = state.worker.counts
    assert stats["attempted"] == len(state.sent) == state.observations.counts["observed"]
    assert stats["attempted"] == stats["enqueued"] + stats["dropped_full"]
    assert stats["dequeued"] == stats["enqueued"] == stats["persisted"] + stats["write_failed"]
    assert not state.shield.counts["outstanding"] and state.worker.queue.empty()


def drop_inspection_refs(state):
    references = [weakref.ref(item) for item in state.queued]
    state.queued.clear()
    return references


@pytest.mark.parametrize("case", ["writer_pause", "writer_failure", "consumer_pause",
                                  "consumer_failure", "stale", "shutdown", "registry"])
def test_isolated_faults(monkeypatch, registry, writer_engine, case):
    async def run():
        entered = asyncio.Event()
        release = asyncio.Event()
        settings = config(json.dumps(RULES), telemetry_enabled=True, observation_capacity=1)
        monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
        if case in ("consumer_pause", "shutdown", "stale"):
            monkeypatch.setattr(proxy, "ShieldWorker", lambda cfg: Paused(cfg, 1))
        if case == "consumer_failure":
            def fail(*args):
                raise ValueError("synthetic failure")
            monkeypatch.setattr(worker, "sanitize", fail)

        async with harness(monkeypatch, settings) as (client, state):
            shield = state.shield
            writer = state.worker
            if case == "registry":
                async def unavailable(*args):
                    raise proxy.RegistryUnavailable()
                monkeypatch.setattr(proxy, "lookup_registration", unavailable)
                assert (await client.get(GET)).status_code == 503
                assert not state.sent and not shield.counts["attempted"]
                check_delivery(state)
                return
            if case == "writer_pause":
                # Hold the first database insert on its existing writer thread.
                loop = asyncio.get_running_loop()

                @event.listens_for(writer_engine, "before_cursor_execute")
                def pause(conn, cursor, statement, *args):
                    if statement.startswith("INSERT"):
                        loop.call_soon_threadsafe(entered.set)
                        asyncio.run_coroutine_threadsafe(release.wait(), loop).result(5)

            if case == "writer_failure":
                @event.listens_for(writer_engine, "before_cursor_execute")
                def refuse(conn, cursor, statement, *args):
                    if statement.startswith("INSERT"):
                        raise ConnectionError("synthetic refusal")
            try:
                for i in range(3):
                    response = await client.get(GET)
                    assert response.status_code == 201 and response.content == b"original"
                    if case == "writer_pause":
                        await asyncio.wait_for(entered.wait(), 2)
                    else:
                        await asyncio.wait_for(writer.queue.join(), 5)
                    if isinstance(shield, Paused):
                        await asyncio.wait_for(shield.entered.wait(), 1)
                    else:
                        await asyncio.wait_for(shield.queue.join(), 1)
                refs = drop_inspection_refs(state)
                assert len(state.sent) == shield.counts["attempted"] == 3
                if case == "writer_pause":
                    assert writer.counts["dropped_full"] == 1 and shield.counts["success"] == 3
                if isinstance(shield, Paused):
                    assert writer.counts["persisted"] == 3 and shield.counts["full"] == 1
                    if case == "shutdown":
                        await asyncio.wait_for(shield.stop(), 1.5)
                        assert shield.counts["shutdown_discard"] == shield.counts["unresolved"] == 1
                    else:
                        if case == "stale":
                            shield.configuration = proxy.configure(settings)
                        shield.release.set()
            finally:
                release.set()
            await asyncio.wait_for(writer.queue.join(), 5)
            await asyncio.wait_for(shield.queue.join(), 2)
            check_delivery(state)
            assert writer.counts["write_failed"] == (3 if case == "writer_failure" else 0)
            assert shield.counts["sanitizer_failure"] == (3 if case == "consumer_failure" else 0)
            assert shield.counts["stale"] == (2 if case == "stale" else 0)
            expected = {"stale": 0, "shutdown": 0, "consumer_failure": 0, "consumer_pause": 2}
            assert shield.counts["success"] == expected.get(case, 3)
            gc.collect()
            assert all(ref() is None for ref in refs)

    asyncio.run(run())


def post_request(app, raw, disconnect):
    messages = [{"type": "http.request", "body": raw}]

    async def receive():
        if messages:
            return messages.pop()
        await disconnect.wait()
        return {"type": "http.disconnect"}

    return Request({
        "type": "http", "app": app, "method": "POST", "path": POST,
        "raw_path": POST.encode(), "query_string": b"",
        "headers": [(b"host", b"local"), (b"content-type", b"application/json"),
                    (b"content-length", str(len(raw)).encode())],
    }, receive)


def test_concurrent_disconnect_deadline_and_failed_send(monkeypatch, registry, writer_engine):
    async def run():
        monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
        async with harness(monkeypatch, telemetry=True) as (client, state):
            state.release.clear()
            state.upstream_deadline = 0.25
            disconnected = asyncio.Event()
            waiting = asyncio.Event()
            requests = [post_request(client._transport.app, BODY, disconnected if i < 4 else waiting)
                        for i in range(8)]
            calls = [asyncio.create_task(proxy.proxy(req)) for req in requests]
            async with asyncio.timeout(2):
                while len(state.sent) < 8:
                    await asyncio.sleep(0)
            await state.shield.queue.join()
            assert state.shield.counts["success"] == 8 and all(not call.done() for call in calls)
            disconnected.set()
            replies = await asyncio.wait_for(asyncio.gather(*calls), 2)
            assert [r.status_code for r in replies] == [400] * 4 + [504] * 4
            assert all(r.headers["x-shadowapm-write-outcome"] == "unknown" for r in replies)
            state.failure = httpx.WriteError("synthetic")
            assert (await client.post(POST, content=BODY, headers=JSON)).status_code == 502
            await state.worker.queue.join()
            await state.shield.queue.join()
            assert len({r.headers["x-correlation-id"] for r in state.sent}) == 9
            assert state.observations.counts["write_uncertain"] == 9
            assert state.shield.counts["success"] == state.worker.counts["persisted"] == 9
            check_delivery(state)

    asyncio.run(run())


@pytest.mark.parametrize("case,size", [
    ("slow", LIMIT), ("denied", LIMIT), ("cancel", LIMIT), ("disconnect", LIMIT),
    ("unavailable", LIMIT), ("disabled", LIMIT), ("above", LIMIT + 1), ("maximum", 1024 * 1024),
])
def test_parse_retention(monkeypatch, case, size):
    async def run():
        settings = config(json.dumps(RULES), "false" if case == "disabled" else "true",
                          telemetry_enabled=False)
        async with harness(monkeypatch, settings) as (client, state):
            if case == "unavailable":
                await state.shield.stop()
            state.denied = case == "denied"
            raw = (b'{"id":1,"token":[' + b"0," * 32750 + b"0]}").ljust(size)
            started, durations, sizes = {}, [], []
            lookup = proxy.lookup_registration
            barrier, release, disconnected = asyncio.Event(), asyncio.Event(), asyncio.Event()
            arrivals = 0

            class Measured(proxy.ParsedBody):
                def __setattr__(self, key, value):
                    if key == "value":
                        if value is not None:
                            started[id(self)] = perf_counter()
                            sizes.append(sys.getsizeof(value) + sys.getsizeof(value["token"]))
                        elif id(self) in started:
                            durations.append((perf_counter() - started.pop(id(self))) * 1000)
                    super().__setattr__(key, value)

            async def delayed(*args):
                nonlocal arrivals
                arrivals += 1
                if arrivals == 8:
                    barrier.set()
                await release.wait()
                return await lookup(*args)

            monkeypatch.setattr(proxy, "ParsedBody", Measured)
            monkeypatch.setattr(proxy, "lookup_registration", delayed)
            baseline = working_set_mib()
            calls = [asyncio.create_task(proxy.proxy(post_request(client._transport.app, raw, disconnected)))
                     for _ in range(8)]
            await asyncio.wait_for(barrier.wait(), 2)
            await asyncio.sleep(0.1)
            held = working_set_mib()
            expected = 8 if case in ("slow", "cancel", "denied", "disconnect") else 0
            assert len(started) == expected
            if case == "cancel":
                for task in calls:
                    task.cancel()
            if case == "disconnect":
                disconnected.set()
                state.release.clear()
            release.set()
            results = await asyncio.wait_for(asyncio.gather(*calls, return_exceptions=True), 5)
            assert not started and len(durations) == expected
            if case == "cancel":
                assert all(isinstance(r, asyncio.CancelledError) for r in results)
            else:
                status = {"denied": 403, "disconnect": 400}.get(case, 201)
                assert all(r.status_code == status for r in results)
            assert len(state.sent) == (0 if case in ("cancel", "denied") else 8)
            assert all(request.content == raw for request in state.sent)
            assert len(state.queued) == (8 if case == "slow" else 0)
            assert all(c.body == Object((("id", Marker.REPLACE),)) for c in state.queued)
            if state.shield:
                await state.shield.queue.join()
                reconcile(state.shield)
            print("RETENTION", case, len(sizes), sum(sizes), round(min(durations, default=0), 2),
                  round(max(durations, default=0), 2), baseline, held, working_set_mib())

    asyncio.run(run())
