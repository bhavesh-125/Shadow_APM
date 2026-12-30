from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from time import monotonic
from uuid import UUID

from backend.app.proxy.validation import ValidatedRequest
from backend.app.schemas.telemetry_metric import GATEWAY_STATUS


@dataclass(frozen=True)
class Observation:
    registered_api_id: int
    correlation_id: UUID
    endpoint: str
    duration_ms: float
    recorded_at: datetime
    status_code: int | None
    error_type: str | None
    client_status_code: int | None
    source: str = "original"
    http_method: str = "GET"


class Observations:
    """Per-process counters and the most recent safe event, owned by the event loop."""

    def __init__(self, submit: Callable[[Observation], None] | None = None):
        self.submit = submit
        self.counts = Counter()
        self.latest: Observation | None = None

    def record(self, event: Observation) -> None:
        if len(json.dumps(asdict(event), default=str).encode()) > 4096:
            raise ValueError("Observation exceeds metadata limit")
        self.latest = event
        self.counts["observed"] += 1
        if self.submit is not None:
            self.submit(event)
        else:
            self.counts["delivery_disabled"] += 1


class Attempt:
    def __init__(self, observations: Observations, target: ValidatedRequest, correlation: UUID):
        self.observations = observations
        self.api_id = target.api_id
        self.template = target.template
        self.method = target.method
        self.write_uncertain = False
        self.correlation = correlation
        self.status: int | None = None

    def start(self) -> None:
        self.observations.counts["forwarded"] += 1
        self.started = monotonic()

    def finish(self, error: str | None) -> None:
        counts = self.observations.counts
        if error:
            counts[error] += 1
            if self.method == "POST" and error not in ("pool_timeout", "connect_timeout"):
                self.write_uncertain = True
                counts["write_uncertain"] += 1
        try:
            event = Observation(
                registered_api_id=self.api_id,
                correlation_id=self.correlation,
                endpoint=self.template,
                http_method=self.method,
                duration_ms=(monotonic() - self.started) * 1000,
                recorded_at=datetime.now(timezone.utc),
                status_code=self.status,
                client_status_code=self.status if error is None else GATEWAY_STATUS[error],
                error_type=error,
            )
            self.observations.record(event)
        except Exception:
            # Metadata failures cannot replace a supported upstream result.
            counts["build_failed"] += 1
