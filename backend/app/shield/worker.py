import asyncio
from collections import Counter
from time import monotonic

from backend.app.shield.contracts import Candidate, Reject, Sanitized, validate_candidate
from backend.app.shield.policy import Configuration
from backend.app.shield.sanitizer import sanitize


class ShieldWorker:
    """Single-loop ownership. Configuration changes take effect by replacement."""

    def __init__(self, configuration: Configuration, capacity: int = 50):
        if type(capacity) is not int or not 1 <= capacity <= 50:
            raise ValueError("invalid_capacity")
        self.configuration = configuration
        self.queue: asyncio.Queue[tuple[float, Candidate]] = asyncio.Queue(capacity)
        self.counts = Counter()
        self.stopping = False
        self.active = False
        self.echo = None
        self.task = asyncio.create_task(self._consume(), name="shield-consumer")
        self.task.add_done_callback(self._exit)

    @property
    def ready(self) -> bool:
        return bool(self.configuration.policies and not self.stopping
                    and not self.task.done() and not self.task.cancelling())

    def _policy(self, candidate: Candidate):
        return next((policy for policy in self.configuration.policies
                     if policy.route is candidate.metadata.route), None)

    def eligible(self, candidate: Candidate) -> bool:
        return self.ready and self._policy(candidate) is not None

    def submit(self, candidate: Candidate) -> None:
        if not self.ready:
            self.counts["unavailable"] += 1
            return
        self.counts["attempted"] += 1
        try:
            policy = self._policy(candidate)
            if not policy or validate_candidate(policy, candidate) is Reject.CANDIDATE:
                self.counts["submission_failure"] += 1
                return
            self.queue.put_nowait((monotonic(), candidate))
        except asyncio.QueueFull:
            self.counts["full"] += 1
        except Exception:
            self.counts["submission_failure"] += 1
        else:
            self.counts["accepted"] += 1
            self.counts["outstanding"] += 1
            self.counts["peak_depth"] = max(self.counts["peak_depth"], self.queue.qsize())

    def _finish(self, outcome: str) -> None:
        self.counts[outcome] += 1
        self.counts["outstanding"] -= 1
        self.queue.task_done()

    def _discard(self, reason: str) -> None:
        while not self.queue.empty():
            self.queue.get_nowait()
            self._finish(reason)

    def _exit(self, task: asyncio.Task) -> None:
        if not task.cancelled():
            task.exception()
        if not self.stopping:
            self.counts["consumer_exit"] += 1
            self._discard("exit_discard")

    async def _process(self, queued: float, candidate: Candidate) -> str:
        wait = monotonic() - queued
        self.counts["queue_ms"] += wait * 1000
        policy = self._policy(candidate)
        if wait > 2 or policy is None:
            return "stale"
        start = monotonic()
        try:
            result = sanitize(policy, candidate)
            if type(result) is Sanitized:
                if self.echo is not None:
                    self.echo.hook(self.echo.output, candidate, result)
                return "success"
            if result is Reject.OUTPUT:
                return "output_rejected"
            if result is Reject.CANDIDATE:
                return "candidate_rejected"
            return "sanitizer_failure"
        finally:
            self.counts["processing_ms"] += (monotonic() - start) * 1000

    async def _consume(self) -> None:
        while True:
            queued, candidate = await self.queue.get()
            self.active = True
            outcome = "unresolved"
            try:
                outcome = await self._process(queued, candidate)
            except asyncio.CancelledError:
                # End here so the task cannot retain a cancelled item's traceback.
                return
            except Exception:
                outcome = "sanitizer_failure"
            finally:
                del candidate
                self.active = False
                self._finish(outcome)
            if self.stopping:
                return
            # With no backlog the next queue.get() already suspends this task.
            # Keep the fairness yield between consecutive ready items.
            if not self.queue.empty():
                await asyncio.sleep(0)

    async def stop(self) -> None:
        self.stopping = True
        self._discard("shutdown_discard")
        try:
            if self.active:
                await asyncio.wait({self.task}, timeout=1)
        finally:
            if not self.task.done():
                self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
