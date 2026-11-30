"""Bound local face work and share small rolling rate limits across processes."""

import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path


class QueueFull(Exception):
    """The face workers and their bounded backlog are occupied."""


class RateLimitExceeded(Exception):
    """No FRS call slot became available within the wait budget."""


class BoundedWorkerPool:
    def __init__(self, workers=2, backlog=8):
        if workers < 1 or backlog < 0:
            raise ValueError("workers must be positive and backlog nonnegative")
        self._slots = threading.BoundedSemaphore(workers + backlog)
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="face-work")

    def run(self, operation):
        if not self._slots.acquire(blocking=False):
            raise QueueFull()
        try:
            future = self._executor.submit(operation)
        except Exception:
            self._slots.release()
            raise
        future.add_done_callback(lambda _: self._slots.release())
        return future.result()

    def shutdown(self):
        self._executor.shutdown(wait=True)


class SQLiteRollingLimiter:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            with db:
                db.execute("""CREATE TABLE IF NOT EXISTS rate_hits (
                    key TEXT NOT NULL, occurred_at REAL NOT NULL
                )""")
                db.execute("CREATE INDEX IF NOT EXISTS rate_hits_key_time ON rate_hits(key, occurred_at)")

    def try_acquire(self, key, limit, window, now=None):
        now = time.time() if now is None else now
        with closing(sqlite3.connect(self.path, timeout=5, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute("DELETE FROM rate_hits WHERE occurred_at <= ?", (now - max(window, 60),))
                count = db.execute(
                    "SELECT COUNT(*) FROM rate_hits WHERE key=? AND occurred_at>?",
                    (key, now - window),
                ).fetchone()[0]
                allowed = count < limit
                if allowed:
                    db.execute("INSERT INTO rate_hits(key, occurred_at) VALUES (?, ?)", (key, now))
                db.execute("COMMIT")
                return allowed
            except Exception:
                db.execute("ROLLBACK")
                raise

    def wait_turn(self, key, limit, window, timeout=5):
        deadline = time.monotonic() + timeout
        while not self.try_acquire(key, limit, window):
            if time.monotonic() >= deadline:
                raise RateLimitExceeded()
            time.sleep(0.05)
