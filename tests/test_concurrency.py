"""Capacity and rate limits shared by check-in requests."""

import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.concurrency import BoundedWorkerPool, QueueFull, SQLiteRollingLimiter


class ConcurrencyTest(unittest.TestCase):
    def test_pool_rejects_when_worker_and_backlog_are_full(self):
        pool = BoundedWorkerPool(workers=1, backlog=0)
        started = threading.Event()
        release = threading.Event()

        def slow_task():
            started.set()
            release.wait(3)
            return "done"

        result = []
        thread = threading.Thread(target=lambda: result.append(pool.run(slow_task)))
        thread.start()
        self.assertTrue(started.wait(2))
        try:
            with self.assertRaises(QueueFull):
                pool.run(lambda: "should not run")
        finally:
            release.set()
            thread.join(3)
            pool.shutdown()
        self.assertEqual(result, ["done"])

    def test_limiter_is_shared_across_instances_and_window_expires(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "limits.sqlite3"
            first = SQLiteRollingLimiter(path)
            second = SQLiteRollingLimiter(path)
            self.assertTrue(first.try_acquire("frs", limit=2, window=1, now=100.0))
            self.assertTrue(second.try_acquire("frs", limit=2, window=1, now=100.0))
            self.assertFalse(first.try_acquire("frs", limit=2, window=1, now=100.0))
            self.assertTrue(second.try_acquire("frs", limit=2, window=1, now=101.01))

    def test_simultaneous_process_like_limiters_allow_only_quota(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "limits.sqlite3"
            limiters = [SQLiteRollingLimiter(path) for _ in range(4)]
            with ThreadPoolExecutor(max_workers=20) as executor:
                results = list(executor.map(
                    lambda index: limiters[index % 4].try_acquire("frs", 8, 1, now=100.0),
                    range(20),
                ))
            self.assertEqual(sum(results), 8)
