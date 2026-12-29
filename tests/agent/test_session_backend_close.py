"""Exercise explicit shutdown only after all outstanding calls have finished."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from agent.session_store import SqliteBackend


def test_backend_close_releases_all_threads_and_allows_reopen(tmp_path):
    path = tmp_path / "sessions.db"
    db = SqliteBackend(str(path))
    ready = Barrier(3)

    def read():
        conn = db._get_conn()
        ready.wait(timeout=10)
        assert conn is db._get_conn()
        assert db.load("entry") is None
        return conn

    with ThreadPoolExecutor(max_workers=3) as pool:
        handles = list(pool.map(lambda i: read(), range(3)))
        assert len(set(handles)) == 3
        db.upsert("entry", "group", {"coverage": ["partial", "empty"]})
        handles.extend([db._conn, db._get_conn()])
        db.close()
        db.close()
        for conn in handles:
            with pytest.raises(sqlite3.ProgrammingError):
                conn.execute("SELECT 1")
        with pytest.raises(sqlite3.ProgrammingError):
            pool.submit(db.load, "entry").result()
        with pytest.raises(sqlite3.ProgrammingError):
            db.load("entry")
        reopened = SqliteBackend(str(path))
        try:
            assert reopened.load("entry") == {"coverage": ["partial", "empty"]}
        finally:
            reopened.close()
