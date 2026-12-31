import asyncio
import weakref
from dataclasses import asdict, replace

import pytest

from backend.app.proxy.persistence import ObservationWorker
from backend.app.shield import worker
from backend.app.shield.contracts import Marker, Object, Reject
from backend.app.shield.policy import Configuration
from backend.app.shield.worker import ShieldWorker
from backend.tests.test_observation_worker import observation, registry
from backend.tests.test_shield_json import INTEGER, REMOVE, source
from backend.tests.test_shield_policy import policy


def setup():
    active = policy({"id": INTEGER, "token": REMOVE})
    return active, Configuration("enabled", (active,))


def item(active):
    return source(active, {"id": 723891, "token": "worker-private"})


def test_consumer_yields_between_ready_candidates(monkeypatch):
    async def run():
        active, cfg = setup()
        service = ShieldWorker(cfg)
        events = []
        original = worker.sanitize

        def observe(*args):
            events.append("process")
            asyncio.get_running_loop().call_soon(events.append, "other")
            return original(*args)

        monkeypatch.setattr(worker, "sanitize", observe)
        try:
            for _ in range(3):
                service.submit(item(active))
            await service.queue.join()
            assert events == ["process", "other"] * 3
            assert service.counts["success"] == 3
            reconcile(service)
        finally:
            await service.stop()

    asyncio.run(run())


def reconcile(service):
    counts = service.counts
    assert counts["attempted"] == counts["accepted"] + counts["full"] + counts["submission_failure"]
    outcomes = ("success", "stale", "sanitizer_failure", "output_rejected", "candidate_rejected",
                "shutdown_discard", "exit_discard", "unresolved", "outstanding")
    assert counts["accepted"] == sum(counts[key] for key in outcomes)
    assert counts["outstanding"] == service.queue.qsize() + int(service.active)


class Paused(ShieldWorker):
    def __init__(self, *args):
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        super().__init__(*args)

    async def _process(self, queued, candidate):
        self.entered.set()
        await self.release.wait()
        return await super()._process(queued, candidate)


def test_fifo_and_release(monkeypatch):
    active, config = setup()
    seen = []
    original = worker.sanitize

    def inspect(policy, candidate):
        result = original(policy, candidate)
        assert result.body == Object((("id", 1),))
        seen.append(result.metadata.correlation)
        return result

    monkeypatch.setattr(worker, "sanitize", inspect)

    async def run():
        service = Paused(config)
        expected, refs = [], []
        for i in range(52):
            candidate = item(active)
            expected.append(candidate.metadata.correlation)
            refs.append(weakref.ref(candidate))
            service.submit(candidate)
            if i == 0:
                await service.entered.wait()
        del candidate
        reconcile(service)
        assert service.active and service.queue.qsize() == 50
        assert service.counts["full"] == 1 and refs[-1]() is None
        for _, queued in service.queue._queue:
            assert "worker-private" not in str(asdict(queued))
            assert queued.body == Object((("id", Marker.REPLACE),))
        del queued
        service.release.set()
        await asyncio.sleep(0)
        assert len(seen) == 1
        await service.queue.join()
        assert seen == expected[:51] and service.counts["success"] == 51
        assert all(ref() is None for ref in refs)
        await service.stop()
        reconcile(service)

    asyncio.run(run())


@pytest.mark.parametrize("capacity", [0, 51, True])
def test_bad_capacity(capacity):
    with pytest.raises(ValueError):
        ShieldWorker(setup()[1], capacity)


@pytest.mark.parametrize("mode", ["stop", "cancel", "finish"])
def test_shutdown(mode):
    async def run():
        active, config = setup()
        service = Paused(config, 2)
        candidate = item(active)
        ref = weakref.ref(candidate)
        service.submit(candidate)
        await service.entered.wait()
        service.submit(candidate)
        del candidate
        if mode == "cancel":
            service.task.cancel()
            await asyncio.gather(service.task, return_exceptions=True)
            assert service.counts["consumer_exit"] == service.counts["exit_discard"] == 1
        else:
            stopping = asyncio.create_task(service.stop())
            await asyncio.sleep(0)
            assert not service.ready and service.counts["shutdown_discard"] == 1
            if mode == "finish":
                service.release.set()
            await asyncio.wait_for(stopping, 1.5)
        await service.stop()
        assert service.counts["unresolved"] == int(mode != "finish")
        assert service.counts["success"] == int(mode == "finish")
        assert ref() is None
        reconcile(service)

    asyncio.run(run())


@pytest.mark.parametrize("revision", [True, False])
def test_expiry_or_policy_change(monkeypatch, revision):
    async def run():
        active, config = setup()
        service = ShieldWorker(config)
        now = 0
        monkeypatch.setattr(worker, "monotonic", lambda: now)
        service.submit(item(active))
        now = 2
        await service.queue.join()
        assert service.counts["success"] == 1
        service.submit(item(active))
        if revision:
            changed = replace(active, route=replace(active.route, revision=2))
            service.configuration = Configuration("enabled", (changed,))
        else:
            now += 2.001
        await service.queue.join()
        assert service.counts["stale"] == 1
        await service.stop()
        reconcile(service)

    asyncio.run(run())


def test_failures_and_telemetry(registry, writer_engine, monkeypatch, caplog):
    def fail(*args):
        raise RuntimeError("failure-private")

    async def run():
        active, config = setup()
        service = ShieldWorker(config)
        telemetry = ObservationWorker(writer_engine, ("/health",))
        try:
            candidate = item(active)
            service.submit(replace(candidate, body=Object((("id", "unsafe"),))))
            with monkeypatch.context() as patch:
                patch.setattr(service.queue, "put_nowait", fail)
                service.submit(candidate)
            assert service.counts["submission_failure"] == 2
            for fn in (fail, lambda *_: Reject.OUTPUT):
                monkeypatch.setattr(worker, "sanitize", fn)
                service.submit(candidate)
                await service.queue.join()
                telemetry.submit(observation())
            assert service.counts["sanitizer_failure"] == service.counts["output_rejected"] == 1
            service.task.cancel()
            await asyncio.gather(service.task, return_exceptions=True)
            service.submit(candidate)
            telemetry.submit(observation())
            assert service.counts["unavailable"] == 1
            reconcile(service)
        finally:
            await service.stop()
            await telemetry.stop()
        assert telemetry.counts["persisted"] == 3
        assert "failure-private" not in caplog.text + repr(service.counts)

    asyncio.run(run())
