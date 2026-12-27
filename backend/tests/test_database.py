
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal, get_db


def test_session_local_creates_session(monkeypatch):
    test_engine = create_engine("sqlite://")

    monkeypatch.setattr(
        "backend.app.database.get_engine",
        lambda: test_engine,
    )

    db = SessionLocal()

    try:
        assert isinstance(db, Session)
        assert db.is_active
    finally:
        db.close()
        test_engine.dispose()


def test_get_db_yields_session_and_closes_it(monkeypatch):
    mock_session = MagicMock(spec=Session)

    monkeypatch.setattr(
        "backend.app.database.SessionLocal",
        lambda: mock_session,
    )

    db_generator = get_db()
    db = next(db_generator)

    assert db is mock_session

    with pytest.raises(StopIteration):
        next(db_generator)

    mock_session.close.assert_called_once()


def test_get_db_closes_session_after_exception(monkeypatch):
    mock_session = MagicMock(spec=Session)

    monkeypatch.setattr(
        "backend.app.database.SessionLocal",
        lambda: mock_session,
    )

    db_generator = get_db()
    next(db_generator)

    db_generator.close()

    mock_session.close.assert_called_once()
