"""Opt-in live privacy gate. Only fixed boundary labels may reach pytest output.

PYTEST_DONT_REWRITE
"""
import asyncio
from collections import Counter
from dataclasses import asdict
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import logging
from pathlib import Path
import subprocess
import time
import traceback
from tempfile import TemporaryDirectory
from threading import Thread
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
import uvicorn

from backend.app.config import Settings
from backend.app.main import app
from backend.app.models import RegisteredAPI, TelemetryMetric
from backend.app.routers import proxy
from backend.app.shield import worker
from backend.app.shield.contracts import Marker, Object, Sanitized
from backend.tests.fixtures.catalog import Catalog
from backend.tests.test_proxy_live import DEMO, ORIGIN, SERVERS
from backend.tests.test_proxy_profiles import PROFILE
from backend.tests.test_shield_policy import booking, spec
from backend.tests.test_shield_worker import reconcile


class Audit(logging.Handler):
    def __init__(self):
        super().__init__()
        self.markers = {name: uuid4().hex for name in (
            "credential", "baggage", "accept", "caller_uuid", "unknown", "denied", "malformed"
        )}
        for name in ("movie_path", "catalog_path", "show_id", "seat"):
            self.markers[name] = str(10**13 + uuid4().int % 10**13)
        self.markers["query"] = str(10**8 + uuid4().int % (9 * 10**8))
        self.markers["show_path"] = "/shows/" + "0" * 16 + "1"
        self.markers["failure"] = uuid4().hex
        self.hits = set()
        self.logs = Counter()

    def check(self, sink, text):
        for surface, marker in self.markers.items():
            if marker in text:
                self.hits.add((sink, surface))

    def emit(self, record):
        self.logs[record.name] += 1
        self.check("runtime log", self.format(record))

    def inspect_exports(self, folder, correlations):
        seen = []
        spans = []
        for path in folder.glob("*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                span = json.loads(line)
                spans.append(span)
                self.check("entire export", line)
                span = span.copy()
                attrs = span.pop("attributes", {})
                uid = attrs.get("shadowapm.correlation_id")
                if span["kind"] == "SpanKind.SERVER" and uid:
                    seen.append(uid)
                self.check("exported span", json.dumps(span))
                for key, value in attrs.items():
                    field = key if key in {"http.target", "http.url", "url.path", "url.full",
                                          "http.route", "http.user_agent"} else "other"
                    source = "MovieBookingAPI" if path.name == "movie-app-original.jsonl" else "dependency"
                    scope = "proxied" if uid in correlations else "other"
                    self.check(f"{source} {scope} {field}", json.dumps([key, value]))
        assert Counter(seen) == Counter(correlations)
        entry, = [s for s in spans if s["attributes"].get("shadowapm.correlation_id") == correlations[-1]]
        trace = [s for s in spans if s["context"]["trace_id"] == entry["context"]["trace_id"]]
        client, = [s for s in trace if s["kind"] == "SpanKind.CLIENT"]
        dependency, = [s for s in trace if s["kind"] == "SpanKind.SERVER" and s is not entry]
        assert dependency["parent_id"] == client["context"]["span_id"]
        assert entry["attributes"]["http.route"] == "/shows/{show_id}/seats"
        for item in (client, dependency):
            assert item["attributes"]["http.route"] == "/seats/{show_id}"
        for item in (entry, client, dependency):
            assert item["attributes"]["http.status_code"] == 200
            assert item["start_time"] and item["end_time"]


class ReportAudit:
    """Check the rendered test report before pytest sends it to reporters."""

    def __init__(self, audit, nodeid):
        self.audit = audit
        self.nodeid = nodeid

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtest_makereport(self, item, call):
        result = yield
        if item.nodeid == self.nodeid:
            report = result.get_result()
            self.audit.check("pytest report", str(vars(report)))
            if any(sink == "pytest report" for sink, _ in self.audit.hits):
                report.outcome = "failed"
                report.sections.clear()
                report.longrepr = "Privacy gate blocked by test report"


def request(port, path, body=None, headers=None):
    # Separate caller from the proxy's HTTPX/httpcore logging boundary.
    client = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        client.request("GET" if body is None else "POST", path, body=body, headers=headers or {})
        response = client.getresponse()
        return response.status, response.read(), dict(response.getheaders())
    finally:
        client.close()


async def exercise(audit, factory, monkeypatch, received):
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0,
                                          log_config=None, proxy_headers=False))
    task = asyncio.create_task(server.serve())
    markers = audit.markers
    movie = "/movies/" + markers["movie_path"]
    catalog = "/v1/items/" + markers["catalog_path"] + "?page=" + markers["query"]
    candidates, outputs, sent = [], [], []
    correlations = []
    try:
        async with asyncio.timeout(10):
            while not server.started:
                assert not task.done()
                await asyncio.sleep(0.02)
        port = server.servers[0].sockets[0].getsockname()[1]
        state = app.state
        state.registry_session = factory
        original = worker.sanitize
        transport = state.transport.handle_async_request

        def inspect(policy, candidate):
            audit.check("candidate", str(asdict(candidate)) + repr(candidate))
            candidates.append(candidate.metadata.correlation)
            result = original(policy, candidate)
            if isinstance(result, Sanitized):
                audit.check("output", str(asdict(result)) + repr(result))
                outputs.append(result.metadata.correlation)
                if policy.route.method == "POST":
                    assert candidate.body == Object((("show_id", Marker.REPLACE),))
                    assert result.body == Object((("show_id", 1),))
                if policy.route.api_id == 2:
                    assert result.metadata.query.fields == (("page", 1),)
            return result

        async def observe(outbound):
            sent.append((outbound.headers["x-correlation-id"], outbound.content))
            return await transport(outbound)

        monkeypatch.setattr(worker, "sanitize", inspect)
        monkeypatch.setattr(state.transport, "handle_async_request", observe)
        headers = {"X-API-Key": markers["credential"], "Baggage": markers["baggage"],
                   "Accept": markers["accept"], "X-Correlation-ID": markers["caller_uuid"]}
        for api, path, origin in [(2, catalog, 9201), (1, movie, 9001)]:
            # The direct movie control uses the same missing-resource outcome without a marker.
            control = "/movies/9999" if api == 1 else path
            direct = await asyncio.to_thread(request, origin, control)
            reply = await asyncio.to_thread(request, port, f"/proxy/{api}" + path, None, headers)
            assert reply[:2] == direct[:2]
            assert reply[2]["content-type"] == direct[2]["Content-Type" if api == 2 else "content-type"]
            uid = reply[2]["x-correlation-id"]
            if api == 1:
                correlations.append(uid)
            else:
                assert received == [None, uid]
            assert sent[-1] == (uid, b"")
        for extra in (False, True):
            payload = {"show_id": int(markers["show_id"]), "seats": [int(markers["seat"])]}
            if extra:
                payload["unknown"] = markers["unknown"]
            raw = json.dumps(payload).encode()
            status, _, hdr = await asyncio.to_thread(request, port, "/proxy/1/bookings", raw,
                                                     {"Content-Type": "application/json"})
            assert status == (422 if extra else 404)
            correlations.append(hdr["x-correlation-id"])
            assert sent[-1] == (correlations[-1], raw)
        for path, body, hdr, expected in [
            ("/proxy/1/movies", None, {"Authorization": markers["denied"]}, 403),
            ("/proxy/2/movies", None, {}, 404),
            ("/proxy/1/bookings", markers["malformed"].encode(), {"Content-Type": "application/json"}, 400),
        ]:
            status, content, _ = await asyncio.to_thread(request, port, path, body, hdr)
            assert status == expected
            audit.check("proxy validation response", str(content))
        await asyncio.wait_for(state.shield.queue.join(), 5)
        await asyncio.wait_for(state.worker.queue.join(), 10)
        reconcile(state.shield)
        assert len(sent) == len(set(uid for uid, _ in sent)) == 4
        assert candidates == outputs == [UUID(uid) for uid, _ in sent[:3]]
        assert state.shield.counts["attempted"] == state.shield.counts["success"] == 3
        assert state.shield.counts["unsafe_input"] == 1
        assert state.worker.counts["persisted"] == 4
        for counters in (state.shield.counts, state.observations.counts, state.worker.counts):
            audit.check("counters", str(counters))
        audit.check("diagnostics", state.shield_reason)
        with factory() as db:
            rows = db.scalars(select(TelemetryMetric)).all()
            assert {str(row.correlation_id) for row in rows} == {uid for uid, _ in sent}
            assert Counter((row.registered_api_id, row.endpoint) for row in rows) == Counter({
                (1, "/movies/{movie_id}"): 1, (1, "/bookings"): 2, (2, "/v1/items/{id}"): 1,
            })
            for row in rows:
                audit.check("telemetry", str(vars(row)))

        # Trigger a real application -> dependency call and compare the response.
        direct = await asyncio.to_thread(request, 9001, "/shows/1/seats")
        path = "/proxy/1" + markers["show_path"] + "/seats"
        reply = await asyncio.to_thread(request, port, path, None, headers)
        assert direct[:2] == reply[:2] and reply[0] == 200
        assert direct[2]["content-type"] == reply[2]["content-type"]
        correlations.append(reply[2]["x-correlation-id"])
        assert sent[-1] == (correlations[-1], b"")

        # Format the actual proxy exception at the API boundary. The internal
        # transport error contains a marker and must stay out of the traceback.
        forward = proxy.forward

        async def fail(outbound):
            sent.append((outbound.headers["x-correlation-id"], outbound.content))
            raise httpx.WriteError(markers["failure"], request=outbound)

        async def inspect_failure(*args, **kwargs):
            try:
                return await forward(*args, **kwargs)
            except proxy.PolicyError as exc:
                audit.check("exception formatting", "".join(traceback.format_exception(exc)))
                logging.getLogger("backend.app").exception("controlled transport failure")
                raise

        monkeypatch.setattr(state.transport, "handle_async_request", fail)
        monkeypatch.setattr(proxy, "forward", inspect_failure)
        failed = await asyncio.to_thread(request, port, "/proxy/1" + movie, None, headers)
        assert failed[0] == 502 and audit.logs["backend.app"] == 1
        audit.check("error response", str(failed))
        await asyncio.wait_for(state.worker.queue.join(), 10)
        await asyncio.wait_for(state.shield.queue.join(), 5)
        reconcile(state.shield)
        assert len(sent) == len(set(uid for uid, _ in sent)) == 6
        assert state.shield.counts["attempted"] == state.shield.counts["success"] == 5
        assert state.worker.counts["attempted"] == state.worker.counts["persisted"] == 6
        assert state.worker.counts["enqueued"] == state.worker.counts["dequeued"] == 6
        assert candidates == outputs == [UUID(sent[i][0]) for i in (0, 1, 2, 4, 5)]
        with factory() as db:
            rows = db.scalars(select(TelemetryMetric)).all()
            assert len(rows) == 6
            for row in rows:
                audit.check("telemetry", str(vars(row)))
        for counters in (state.shield.counts, state.observations.counts, state.worker.counts):
            audit.check("counters", str(counters))
        return correlations
    finally:
        server.should_exit = True
        await asyncio.wait_for(task, 15)


@pytest.mark.skipif(not DEMO, reason="requires isolated MovieBookingAPI fixture")
def test_live_privacy(monkeypatch, stage3_db, writer_engine, request, caplog):
    factory = sessionmaker(stage3_db)
    with factory.begin() as db:
        db.add_all([RegisteredAPI(id=1, name="Movie", base_url=ORIGIN),
                    RegisteredAPI(id=2, name="Catalog", base_url="http://127.0.0.1:9201/v1")])
    rules = [spec(api_id=1, template="/movies/{movie_id}"),
             spec(api_id=1, template="/shows/{show_id}/seats"),
             spec(api_id=2, template=PROFILE["routes"][0], query="one"),
             dict(booking({"show_id": {"replace": "integer"}, "seats": {"remove": True}}), api_id=1)]
    settings = Settings(_env_file=None, environment="test", proxy_original_api_id=1,
                        proxy_profiles=[PROFILE | {"query_max": 999999999}],
                        telemetry_enabled=True, shield_enabled=True, shield_policies=json.dumps(rules))
    monkeypatch.setattr(proxy, "settings", settings)
    monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
    audit = Audit()
    request.config.pluginmanager.register(ReportAudit(audit, request.node.nodeid))
    for name in ("uvicorn.access", "uvicorn.error", "httpx", "httpcore", "backend.app"):
        logger = logging.getLogger(name)
        monkeypatch.setattr(logger, "handlers", [audit])
        monkeypatch.setattr(logger, "propagate", False)
        caplog.set_level(logging.DEBUG, logger=name)
    received = []

    class RecordingCatalog(Catalog):
        def do_GET(self):
            received.append(self.headers.get("X-Correlation-ID"))
            super().do_GET()

    demo = Path(DEMO).resolve()
    with TemporaryDirectory(prefix="shield-live-") as folder:
        run = Path(folder)
        with ThreadingHTTPServer(("127.0.0.1", 9201), RecordingCatalog) as catalog:
            thread = Thread(target=catalog.serve_forever, daemon=True)
            thread.start()
            process = subprocess.Popen([demo / ".venv/Scripts/python.exe", "-B", "-c", SERVERS, demo],
                                       cwd=run, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            try:
                for _ in range(300):
                    if (run / "ready").exists():
                        break
                    assert process.poll() is None
                    time.sleep(0.1)
                assert (run / "ready").exists()
                correlations = asyncio.run(exercise(audit, factory, monkeypatch, received))
            finally:
                catalog.shutdown()
                thread.join()
                (run / "stop").touch()
                logs, _ = process.communicate(timeout=30)
            assert process.returncode == 0
            audit.check("demo output", logs.decode(errors="replace"))
            audit.inspect_exports(run / "data/traces", correlations)
    for path in Path("docs/evidence/stage-4").glob("*.md"):
        audit.check("permanent evidence", path.read_text(encoding="utf-8"))
    if audit.hits:
        pytest.fail("Privacy gate blocked: " + str(sorted(audit.hits)), pytrace=False)
    assert audit.logs["uvicorn.access"] and audit.logs["uvicorn.error"]
    assert any(name.startswith("httpcore") for name in audit.logs)
