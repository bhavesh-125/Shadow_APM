"""Explicit Windows-only controls for the isolated integration cluster."""
import argparse
import os
from pathlib import Path
import secrets
import socket
import subprocess

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine


BIN = Path(r"C:\Program Files\PostgreSQL\16\bin")
ROOT = Path(os.environ.get("LOCALAPPDATA", ".")) / "ShadowAPM-Stage3-PG16"
DATA = ROOT / "data"
KEY = ROOT / "password"
NAME = "shadowapm_stage3_test"
USER = "stage3_fixture"


def connection_options():
    port = int((ROOT / "port").read_text())
    if not 49152 <= port <= 65535:
        raise RuntimeError("Unexpected test port")
    return dict(host="127.0.0.1", hostaddr="127.0.0.1", port=port, user=USER,
                password=KEY.read_text().strip(), connect_timeout=3, sslmode="disable")


def verify(connection, database=NAME):
    row = connection.execute(
        "SELECT current_database(), current_user, inet_server_addr()::text, "
        "inet_server_port(), current_setting('data_directory'), "
        "current_setting('listen_addresses')"
    ).fetchone()
    if (row[:4] != (database, USER, "127.0.0.1/32", connection_options()["port"])
            or Path(row[4]).resolve() != DATA.resolve() or row[5] != "127.0.0.1"):
        raise RuntimeError("Refusing non-fixture PostgreSQL target")


def control(action):
    args = [BIN / "pg_ctl.exe", "-D", DATA, "-w", action]
    if action == "start":
        args.extend(["-l", ROOT / "server.log"])
    subprocess.run(args, check=True)


def new_engine(schema):
    options = connection_options()
    with psycopg.connect(dbname=NAME, **options) as db:
        verify(db)
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))

    def connect():
        db = psycopg.connect(dbname=NAME, options=f"-c search_path={schema}", **options)
        try:
            verify(db)
            db.rollback()
            return db
        except Exception:
            db.close()
            raise

    return create_engine("postgresql+psycopg://", creator=connect, hide_parameters=True)


def migrate(engine, target, *, downgrade=False):
    with engine.begin() as connection:
        verify(connection.connection.driver_connection)
        schema = connection.exec_driver_sql("SELECT current_schema()").scalar_one()
        if not schema or not schema.startswith("run_"):
            raise RuntimeError("Expected an isolated test schema")
        config = Config("alembic.ini", attributes={"connection": connection})
        operation = command.downgrade if downgrade else command.upgrade
        operation(config, target)


def provision():
    ROOT.mkdir()
    account = subprocess.check_output(["whoami"], text=True).strip()
    subprocess.run(["icacls", ROOT, "/inheritance:r", "/grant:r", account + ":(OI)(CI)F"],
                   check=True, stdout=subprocess.DEVNULL)
    KEY.write_text(secrets.token_urlsafe(40) + "\n", encoding="ascii")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    (ROOT / "port").write_text(str(port))
    subprocess.run([BIN / "initdb.exe", "-D", DATA, "-U", USER, "--auth=scram-sha-256",
                    "--pwfile", KEY, "--encoding=UTF8", "--locale=C"], check=True)
    with (DATA / "postgresql.conf").open("a") as config:
        config.write(f"\nlisten_addresses = '127.0.0.1'\nport = {port}\n")
    control("start")
    with psycopg.connect(dbname="postgres", autocommit=True, **connection_options()) as db:
        verify(db, "postgres")
        db.execute("CREATE DATABASE shadowapm_stage3_test")
    print("Provisioned", NAME, port)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["provision", "start", "stop", "status"])
    action = parser.parse_args().action
    if action == "provision":
        provision()
    else:
        control(action)
