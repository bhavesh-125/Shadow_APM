import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from time import monotonic

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from backend.app.database import build_database_url
from backend.app.models.telemetry_metric import TelemetryMetric
from backend.app.proxy.observation import Observation
from backend.app.schemas.telemetry_metric import OriginalMetricCreate


# No identity-map entry or generated ID is needed by the one-way writer.
_insert_metric = TelemetryMetric.__table__.insert().inline()


def create_writer_engine() -> Engine:
    return create_engine(
        build_database_url(), pool_size=1, max_overflow=0, pool_timeout=1,
        pool_pre_ping=True, hide_parameters=True,
        connect_args={
            "connect_timeout": 2,
            "options": "-c statement_timeout=2000 -c lock_timeout=1000",
            "tcp_user_timeout": 3000,
        },
    )


def persist(engine: Engine, observation: Observation, templates: tuple[str, ...]) -> str:
    # This entire transaction runs on one worker thread. Never return an ORM object.
    if observation.endpoint not in templates:
        return "invalid"
    metric = OriginalMetricCreate.model_validate(observation)
    with Session(engine) as session:
        try:
            session.execute(_insert_metric, metric.model_dump())
        except Exception:
            session.rollback()
            raise
        try:
            session.commit()
        except Exception:
            # The server may have committed before the acknowledgement was lost.
            return "commit_unknown"
    return "persisted"


class ObservationWorker:
    """One bounded FIFO per process. Only the owning event loop updates counters."""

    def __init__(self, engine: Engine, templates: tuple[str, ...], capacity: int = 100):
        if not 1 <= capacity <= 100:
            raise ValueError("Invalid observation capacity")
        self.engine = engine
        self.templates = templates
        self.queue: asyncio.Queue[tuple[float, Observation]] = asyncio.Queue(capacity)
        self.counts = Counter()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="telemetry")
        self.stopping = False
        self.degraded = False
        self.task = asyncio.create_task(self._consume(), name="observation-consumer")
        self.task.add_done_callback(self._on_exit)

    @property
    def ready(self) -> bool:
        return not self.stopping and not self.task.done()

    def _on_exit(self, task: asyncio.Task) -> None:
        if not task.cancelled():
            task.exception()
        if not self.stopping:
            self.degraded = True
            self.counts["worker_exits"] += 1

    def submit(self, event: Observation) -> None:
        if not self.ready:
            self.counts["skipped"] += 1
            return
        self.counts["attempted"] += 1
        try:
            self.queue.put_nowait((monotonic(), event))
        except asyncio.QueueFull:
            self.counts["dropped_full"] += 1
        except Exception:
            self.counts["insertion_errors"] += 1
        else:
            self.counts["enqueued"] += 1
            self.counts["peak_depth"] = max(self.counts["peak_depth"], self.queue.qsize())

    def _write(self, event: Observation) -> tuple[str, float]:
        start = monotonic()
        try:
            outcome = persist(self.engine, event, self.templates)
        except Exception:
            outcome = "write_failed"
        return outcome, (monotonic() - start) * 1000

    async def _consume(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            queued, event = await self.queue.get()
            try:
                self.counts["dequeued"] += 1
                self.counts["queue_wait_ms"] += (monotonic() - queued) * 1000
                outcome, duration = await loop.run_in_executor(self.executor, self._write, event)
                self.counts[outcome] += 1
                self.counts[outcome + "_ms"] += duration
                self.degraded = outcome != "persisted"
            except asyncio.CancelledError:
                self.counts["inflight_unknown"] += 1
                raise
            except Exception:
                self.counts["worker_failed_item"] += 1
                raise
            finally:
                self.queue.task_done()
                del event

    async def stop(self, timeout: float = 5.0) -> None:
        self.stopping = True
        drain = asyncio.create_task(self.queue.join())
        try:
            await asyncio.wait((drain, self.task), timeout=timeout,
                               return_when=asyncio.FIRST_COMPLETED)
        finally:
            drain.cancel()
            self.task.cancel()
            await asyncio.gather(drain, self.task, return_exceptions=True)
            while not self.queue.empty():
                self.queue.get_nowait()
                self.queue.task_done()
                self.counts["shutdown_discarded"] += 1
            # A cancelled await cannot stop a blocking database call. Dispose on
            # its owning thread once that call finishes, even after drain expiry.
            disposed = self.executor.submit(self.engine.dispose)
            self.executor.shutdown(wait=False)
            if not self.counts["inflight_unknown"]:
                await asyncio.wrap_future(disposed)
