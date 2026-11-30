"""Offline check-in burst probe; never calls Huawei Cloud."""

import math
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


PNG = b"\x89PNG\r\n\x1a\n" + b"offline-benchmark-photo"


class SlowFakeFaces:
    def search(self, photo):
        time.sleep(0.2)
        return None, None


def run_burst(size):
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(
            db_path=Path(directory) / "checkin.sqlite3",
            face_service=SlowFakeFaces(),
            checkin_ip_limit=1000,
        )
        with TestClient(app) as client:
            def upload(_):
                start = time.perf_counter()
                response = client.post(
                    "/api/checkins", files={"photo": ("test.png", PNG, "image/png")}
                )
                return response.status_code, time.perf_counter() - start

            with ThreadPoolExecutor(max_workers=size) as executor:
                results = list(executor.map(upload, range(size)))
    codes = Counter(status for status, _ in results)
    durations = sorted(seconds for _, seconds in results)
    p95 = durations[math.ceil(len(durations) * 0.95) - 1]
    print(f"{size:>2} simultaneous: {dict(codes)}; p95={p95:.3f}s")


if __name__ == "__main__":
    for count in (1, 10, 30, 50):
        run_burst(count)
