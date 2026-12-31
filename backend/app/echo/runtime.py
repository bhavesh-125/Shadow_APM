"""Volatile single-use join for one supervised, isolated read experiment."""
import asyncio
from collections import Counter
from dataclasses import dataclass
from time import monotonic
from uuid import UUID, uuid4

from backend.app.echo import wire
from backend.app.echo.contracts import parse, require
from backend.app.echo.ledger import Ledger
from backend.app.shield.contracts import Sanitized, validate_output


@dataclass(frozen=True, slots=True, repr=False)
class Startup:
    manifest: str
    engine: object
    schema: str


@dataclass(frozen=True, slots=True, repr=False)
class Job:
    run: UUID
    uid: UUID
    born: float
    output: Sanitized


@dataclass(slots=True, repr=False)
class Slot:
    born: float
    output: Sanitized | None = None
    completed: bool = False


class Echo:
    def __init__(self, grant, policy, ledger, shield):
        self.grant, self.policy, self.db, self.shield = grant, policy, ledger, shield
        self.expires = monotonic() + grant.seconds
        self.next_send = 0.
        self.next_admission = 0.
        self.queue = asyncio.Queue(16)
        self.slots = {}
        self.pending = {}
        self.counts = Counter()
        self.maximum_ms = 0.
        self.active = False
        self.task = None
        self.timer = None

    def step(self, fn, *args):
        started = monotonic()
        try:
            return fn(*args)
        finally:
            elapsed = (monotonic()-started)*1000
            self.maximum_ms = max(elapsed, self.maximum_ms)
            if elapsed > 10:
                self.counts["overrun"] += 1
                self.active = False

    def hook(self, fn, *args):
        try:
            return self.step(fn, *args)
        except Exception:
            self.counts["hook_error"] += 1

    def live(self):
        return (self.active and monotonic() < self.expires and self.shield.ready
                and self.task is not None and not self.task.done()
                and any(p is self.policy for p in self.shield.configuration.policies))

    def expire(self):
        self.timer = None
        while self.slots:
            key = next(iter(self.slots))
            delay = self.slots[key].born + 2 - monotonic()
            if delay > 0:
                self.timer = asyncio.get_running_loop().call_later(delay, self.hook, self.expire)
                break
            del self.slots[key]
            self.counts["missing"] += 1

    def admit(self, candidate):
        uid = candidate.metadata.correlation
        if (not self.live() or candidate.metadata.route is not self.policy.route
                or uid in self.slots or uid in self.pending or len(self.slots) >= 64):
            self.counts["ineligible"] += 1
            return None
        slot = self.slots[uid] = Slot(monotonic())
        self.counts["allocated"] += 1
        if self.timer is None:
            self.expire()
        return slot

    def abort(self, uid, slot):
        if slot is not None and self.slots.get(uid) is slot:
            del self.slots[uid]
            self.counts["aborted"] += 1

    def valid(self, output, uid):
        return (type(output) is Sanitized and validate_output(self.policy, output) is output
                and output.metadata.route is self.policy.route
                and output.metadata.correlation == uid and output.body is None
                and not output.metadata.query.fields and output.metadata.media is None)

    def output(self, candidate, value):
        uid = candidate.metadata.correlation
        slot = self.slots.get(uid)
        if slot is None or slot.output is not None:
            return
        if not self.valid(value, uid):
            self.abort(uid, slot)
            return
        slot.output = value
        self.join(uid, slot)

    def complete(self, uid, slot):
        if self.slots.get(uid) is slot and not slot.completed:
            slot.completed = True
            self.join(uid, slot)

    def join(self, uid, slot):
        if slot.output is None or not slot.completed:
            return
        if not self.live() or monotonic()-slot.born >= 2:
            self.abort(uid, slot)
            return
        del self.slots[uid]
        job = Job(self.grant.run, uid, slot.born, slot.output)
        try:
            self.queue.put_nowait(job)
        except asyncio.QueueFull:
            self.counts["full"] += 1
        else:
            self.pending[uid] = job
            self.counts["enqueued"] += 1
            self.counts["peak"] = max(self.counts["peak"], self.queue.qsize())

    def authorized(self, job):
        return (job.run == self.grant.run and self.live()
                and 0 <= monotonic()-job.born < 2 and self.valid(job.output, job.uid))

    async def process(self, job):
        if (type(job) is not Job or self.pending.pop(job.uid, None) is not job
                or not self.step(self.authorized, job)):
            self.counts["denied"] += 1
            return
        now = monotonic()
        if job.born < self.next_admission:
            self.counts["rate"] += 1
            return
        self.next_admission = job.born + .1
        deadline = min(now+1, job.born+2, self.expires)
        rid = uuid4()
        sent = False

        def authorize():
            nonlocal sent
            if sent or not self.authorized(job) or monotonic() >= deadline:
                return False
            sent = True
            self.next_send = monotonic()+.1
            self.counts["dispatch"] += 1
            return True

        try:
            async with asyncio.timeout_at(deadline):
                # Original completion jitter can bunch independently spaced reads.
                # Shed excess admissions above, then enforce a second wire limit.
                if self.next_send > monotonic():
                    await asyncio.sleep(self.next_send - monotonic())
                if not self.step(self.authorized, job):
                    self.counts["denied"] += 1
                    return
                reserved = await self.db.call(self.db.reserve, job.uid, rid, (now-job.born)*1000)
                if not reserved:
                    self.counts["reservation_denied"] += 1
                    return
                self.counts["reserved"] += 1
                started = monotonic()
                status = None
                try:
                    status = await wire.dispatch(self.grant, self.db, job.uid, rid, authorize, self.step)
                    outcome = "response" if status is not None else "denied"
                except (OSError, ValueError, TimeoutError):
                    if self.db.dead:
                        raise
                    outcome = "unknown" if sent else "failed"
                await self.db.call(self.db.finish, rid, outcome, status, (monotonic()-started)*1000)
                self.counts[outcome] += 1
        except asyncio.CancelledError:
            self.counts["unknown"] += 1
            raise
        except Exception:
            self.counts["unknown"] += 1
            self.counts["audit_stop"] += 1
            self.active = False

    async def consume(self):
        try:
            while self.active:
                job = await self.queue.get()
                try:
                    await self.process(job)
                finally:
                    self.queue.task_done()
                    del job
                if not self.queue.empty():
                    await asyncio.sleep(0)
        except Exception:
            self.counts["consumer_failure"] += 1
        finally:
            self.revoke()

    def revoke(self):
        self.active = False
        if self.timer:
            self.timer.cancel()
        self.counts["aborted"] += len(self.slots)
        self.slots.clear()
        self.pending.clear()
        while not self.queue.empty():
            self.queue.get_nowait()
            self.queue.task_done()
            self.counts["discard"] += 1

    async def stop(self):
        self.revoke()
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        await self.db.close()


async def start(startup, settings, shield):
    require(type(startup) is Startup and shield.ready)
    grant, policy = parse(startup.manifest, shield.configuration.policies, settings)
    ledger = Ledger(startup.engine, grant, settings, policy, startup.schema, .1)
    echo = Echo(grant, policy, ledger, shield)
    try:
        await ledger.call(wire.verify_owner, grant)
        await ledger.call(ledger.open)
        echo.active = True
        echo.task = asyncio.create_task(echo.consume(), name="echo-consumer")
        return echo
    except BaseException:
        await ledger.close()
        raise
