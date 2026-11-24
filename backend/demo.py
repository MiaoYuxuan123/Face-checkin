"""Run the full web flow locally with simulated FRS responses."""

import argparse
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import uvicorn


class DemoFaces:
    def __init__(self):
        self.images = {}
        self.lock = Lock()

    def enroll(self, photo: bytes, external_id: str):
        with self.lock:
            self.images[external_id] = hashlib.sha256(photo).digest()
        return external_id

    def search(self, photo: bytes):
        digest = hashlib.sha256(photo).digest()
        with self.lock:
            matches = [face_id for face_id, stored in self.images.items() if stored == digest]
        return (matches[0], 0.99) if len(matches) == 1 else (None, None)

    def delete(self, face_id: str):
        with self.lock:
            self.images.pop(face_id, None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="face-checkin-demo-") as directory:
        db_path = Path(directory) / "checkin.sqlite3"
        os.environ["CHECKIN_DB"] = str(db_path)
        os.environ["COOKIE_SECURE"] = "0"
        from backend.main import create_app

        print(f"模拟 FRS · 临时数据库 {db_path}", flush=True)
        app = create_app(db_path, DemoFaces(), demo_mode=True)
        uvicorn.run(app, host="127.0.0.1", port=args.port)
