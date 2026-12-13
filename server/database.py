import os
import secrets
import subprocess
from contextlib import closing, contextmanager
from importlib.util import find_spec
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor
from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"


def connect(dsn):
    db = psycopg2.connect(dsn, cursor_factory=RealDictCursor, connect_timeout=18)
    try:
        db.autocommit = True
        with db.cursor() as c:
            c.execute(
                "SET search_path=cinema,public; SET TIME ZONE 5; SET statement_timeout=20000"
            )
        db.autocommit = False
        return db
    except Exception:
        db.close()
        raise


def initialize(dsn, cloud_password=None):
    """Only seed a fresh, dedicated database. Never drop existing objects."""
    with closing(connect(dsn)) as con, con, con.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(715103)")
        c.execute("SELECT to_regnamespace('cinema') AS existing")
        if c.fetchone()["existing"]:
            if cloud_password is not None:
                c.execute("SELECT to_regclass('cinema.hosted_install') AS marker")
                if not c.fetchone()["marker"]:
                    raise RuntimeError(
                        "Use a fresh hosted database, not a local demo schema."
                    )
            c.execute("SELECT id FROM cinema.users LIMIT 1")
            c.execute("SELECT to_regclass('cinema.payments') AS installed")
            if not c.fetchone()["installed"]:
                c.execute((SQL / "04_payments.sql").read_text(encoding="utf8"))
            c.execute("SELECT to_regclass('cinema.refund_requests') AS installed")
            if not c.fetchone()["installed"]:
                c.execute((SQL / "05_operations.sql").read_text(encoding="utf8"))
            return
        for name in (
            "01_schema.sql",
            "02_seed.sql",
            "04_payments.sql",
            "05_operations.sql",
        ):
            c.execute((SQL / name).read_text(encoding="utf8"))
        # No login is available until setup commits. The hosted viewer registers normally.
        if cloud_password is not None:
            c.execute(
                "CREATE TABLE hosted_install (installed_at timestamptz PRIMARY KEY DEFAULT now())"
            )
            c.execute("INSERT INTO hosted_install DEFAULT VALUES")
            c.execute("UPDATE users SET password_hash=NULL")
            c.execute(
                "UPDATE users SET password_hash=%s WHERE role='admin' AND email='admin@cinny.test'",
                (generate_password_hash(cloud_password),),
            )
            if c.rowcount != 1:
                raise RuntimeError("Demo administrator missing.")


@contextmanager
def local_database(state):
    """Private cluster using the PostgreSQL tools distributed with pgserver."""
    binaries = Path(find_spec("pgserver").origin).parent / "pginstall" / "bin"
    role = "levelup" if state.name == ".levelup" else "cinny"
    data = state / "pgdata"

    def run(exe, *args):
        path = binaries / (exe + (".exe" if os.name == "nt" else ""))
        return subprocess.run([str(path), "-D", str(data), *args], check=True)

    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = state / "db-password"
    if not key.exists():
        with key.open("x", encoding="ascii") as f:
            f.write(secrets.token_hex(24) + "\n")
        key.chmod(0o600)
    port = int(os.getenv("CINEMA_PG_PORT", "55439"))
    if not (data / "PG_VERSION").exists():
        run(
            "initdb",
            f"--username={role}",
            "--auth=scram-sha-256",
            "--pwfile=" + str(key),
            "--encoding=UTF8",
            "--locale=C",
        )
        with (data / "postgresql.conf").open("a", encoding="utf8") as f:
            f.write("\nlisten_addresses = '127.0.0.1'\nunix_socket_directories = ''\n")
    dsn = f"host=127.0.0.1 port={port} user={role} dbname=postgres password={key.read_text().strip()}"
    run("pg_ctl", "-l", str(state / "postgres.log"), "-o", f"-p {port}", "-w", "start")
    try:
        yield dsn
    finally:
        run("pg_ctl", "-m", "fast", "-w", "stop")
