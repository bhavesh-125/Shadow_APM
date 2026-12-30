
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database import Base, get_db
from backend.app.main import app
import backend.app.models  # noqa: F401 — registers all ORM models with Base.metadata


@pytest.fixture
def isolated_pg():
    if os.getenv("SHADOWAPM_TEST_PG") != "stage3":
        pytest.skip("requires the isolated stage 3 cluster")
    from backend.tests.stage3_cluster import new_engine

    engine = new_engine("run_" + uuid4().hex)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def stage3_db(isolated_pg):
    from backend.tests.stage3_cluster import migrate

    migrate(isolated_pg, "head")
    return isolated_pg


@pytest.fixture
def writer_engine(stage3_db, monkeypatch):
    from sqlalchemy import URL, event
    from backend.app.proxy import persistence
    from backend.tests.stage3_cluster import NAME, connection_options, verify

    with stage3_db.connect() as conn:
        schema = conn.exec_driver_sql("SELECT current_schema()").scalar_one()
    assert schema.startswith("run_")
    options = connection_options()
    url = URL.create(
        "postgresql+psycopg", username=options["user"], password=options["password"],
        host=options["host"], port=options["port"], database=NAME,
        query={"hostaddr": options["hostaddr"], "sslmode": options["sslmode"]},
    )
    monkeypatch.setattr(persistence, "build_database_url", lambda: url)
    engine = persistence.create_writer_engine()

    @event.listens_for(engine, "connect")
    def select_schema(db, record):
        verify(db)
        db.execute("SELECT set_config('search_path', %s, false)", (schema,))
        db.commit()

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def client():
    # Create a fresh in-memory SQLite database for each test.
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # Create tables using the actual ShadowAPM ORM models.
    Base.metadata.create_all(bind=test_engine)

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    # Replace the application's PostgreSQL dependency with SQLite.
    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()
