from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import tempfile
from threading import Thread
import time
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.config import Settings
from backend.app.database import get_db
from backend.app.main import app
from backend.app.models import RegisteredAPI, TelemetryMetric
from backend.app.routers import proxy, registry
from backend.tests.fixtures.catalog import Catalog
from backend.tests.test_proxy_live import DEMO, ORIGIN, SERVERS


PROFILE = dict(api_id=2, port=9201, base_path="/v1", routes=["/v1/items/{id}"],
               query_key="page", query_max=10)


@pytest.mark.parametrize("override", [
    {"api_id": 1}, {"port": 9002}, {"port": 9101}, {"port": 9102}, {"port": 8000},
    {"routes": ["/v10/items/{id}"]}, {"base_path": "/../v1"},
    {"routes": ["/v1/items/{id}", "/v1/items/{value}"]}, {"host": "example.org"},
])
def test_bad_binding(override):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, proxy_original_api_id=1, proxy_profiles=[PROFILE | override])


@pytest.fixture
def originals():
    demo = Path(DEMO).resolve()
    run = Path(tempfile.mkdtemp(prefix="stage3-portability-"))
    received = []

    class RecordingCatalog(Catalog):
        def do_GET(self):
            received.append(self.headers.get("X-Correlation-ID"))
            super().do_GET()

    with ThreadingHTTPServer(("127.0.0.1", 9201), RecordingCatalog) as catalog:
        thread = Thread(target=catalog.serve_forever, daemon=True)
        thread.start()
        process = subprocess.Popen(
            [demo / ".venv/Scripts/python.exe", "-B", "-c", SERVERS, demo], cwd=run)
        try:
            for _ in range(300):
                assert process.poll() is None
                if (run / "ready").exists():
                    break
                time.sleep(0.1)
            assert (run / "ready").exists()
            yield received
        finally:
            catalog.shutdown()
            thread.join()
            (run / "stop").touch()
            process.wait(timeout=30)


@pytest.mark.skipif(not DEMO, reason="requires independent demo")
def test_configuration_only_onboarding(stage3_db, writer_engine, monkeypatch, originals):
    received = originals
    factory = sessionmaker(stage3_db)

    def sessions():
        with factory() as db:
            yield db

    admin = FastAPI()
    admin.include_router(registry.router)
    admin.dependency_overrides[get_db] = sessions
    catalog = "http://127.0.0.1:9201/v1"
    with TestClient(admin) as client:
        for idx, url in enumerate((ORIGIN, catalog), 1):
            response = client.post("/api-registry", json={"name": f"Demo {idx}", "base_url": url})
            assert response.status_code == 201 and response.json()["id"] == idx

    monkeypatch.setenv("SHADOWAPM_PROXY_PROFILES", json.dumps([PROFILE]))
    settings = Settings(_env_file=None, environment="test", proxy_original_api_id=1,
                        telemetry_enabled=True)
    monkeypatch.setattr(proxy, "settings", settings)
    monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
    monkeypatch.setattr(proxy, "SessionLocal", factory)
    with httpx.Client(trust_env=False) as direct:
        baseline = direct.get(catalog + "/items/4?page=7")
        movie = direct.get(ORIGIN + "/movies")
    assert received == [None]
    with TestClient(app) as client:
        paths = ["/proxy/1/movies", "/proxy/2/v1/items/4?page=7"] * 3
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(client.get, paths))
        expected = {}
        for path, result in zip(paths, replies):
            is_movie = path == paths[0]
            assert result.status_code == 200
            assert result.content == (movie.content if is_movie else baseline.content)
            expected[UUID(result.headers["x-correlation-id"])] = (
                (1, "/movies") if is_movie else (2, "/v1/items/{id}")
            )
        assert len(expected) == 6
        assert {UUID(value) for value in received[1:]} == {
            uid for uid, (api, _) in expected.items() if api == 2
        }
        for path in ("1/v1/items/4", "2/movies", "2/v10/items/4", "2/v1/items/x"):
            assert client.get("/proxy/" + path).status_code == 404
        for query in ("page=0", "page=11", "page=2&page=3", "q=1", "page=%32"):
            assert client.get("/proxy/2/v1/items/4?" + query).status_code == 400
        assert client.post("/proxy/2/bookings", json={}).status_code == 405
        for active, url in ((False, catalog), (True, ORIGIN + "/v1"), (True, catalog + "0")):
            with factory.begin() as db:
                row = db.get(RegisteredAPI, 2)
                row.is_active, row.base_url = active, url
            assert client.get("/proxy/2/v1/items/4").status_code == 403
        assert len(received) == 4
    with factory() as db:
        rows = db.scalars(select(TelemetryMetric)).all()
        assert len(rows) == 6
        assert {r.correlation_id: (r.registered_api_id, r.endpoint) for r in rows} == expected
