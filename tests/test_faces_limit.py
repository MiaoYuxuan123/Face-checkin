"""Each Huawei FRS call consumes a slot from the shared limiter."""

import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

from backend.faces import HuaweiFaces
from huaweicloudsdkcore.exceptions import exceptions


PNG = b"\x89PNG\r\n\x1a\n" + b"face-photo"


class RecordingLimiter:
    def __init__(self):
        self.calls = []

    def wait_turn(self, key, limit, window, timeout=5):
        self.calls.append((key, limit, window))


class FakeClient:
    def detect_face_by_file(self, request):
        return SimpleNamespace(faces=[object()])

    def add_faces_by_file(self, request):
        return SimpleNamespace(faces=[SimpleNamespace(face_id="face-1")])

    def search_face_by_file(self, request):
        return SimpleNamespace(faces=[SimpleNamespace(face_id="face-1", similarity=0.99)])

    def delete_face_by_face_id(self, request):
        return SimpleNamespace(face_number=1)


class HuaweiRateLimitTest(unittest.TestCase):
    def test_each_sdk_operation_consumes_a_shared_slot(self):
        with tempfile.TemporaryDirectory() as directory:
            service = HuaweiFaces.__new__(HuaweiFaces)
            service.face_set_name = "test"
            service.temp_dir = Path(directory)
            service.match_threshold = 0.8
            service.match_min_gap = 0.01
            service.client = FakeClient()
            service.limiter = RecordingLimiter()
            self.assertEqual(service.enroll(PNG, "image-1"), "face-1")
            self.assertEqual(service.search(PNG)[0], "face-1")
            service.delete("face-1")
            self.assertEqual(service.limiter.calls, [("frs", 8, 1)] * 4)

    def test_fr_slowdown_retries_only_a_bounded_number_of_times(self):
        service = HuaweiFaces.__new__(HuaweiFaces)
        service.limiter = RecordingLimiter()
        attempts = []

        def throttled(request):
            attempts.append(1)
            if len(attempts) < 3:
                raise exceptions.ClientRequestException(
                    429, exceptions.SdkError(error_code="FRS.0033", error_msg="throttled")
                )
            return "ok"

        with patch("backend.faces.time.sleep"):
            self.assertEqual(service._call(throttled, object()), "ok")
        self.assertEqual(len(attempts), 3)
        self.assertEqual(len(service.limiter.calls), 3)
