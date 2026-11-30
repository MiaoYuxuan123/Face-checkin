"""Huawei Cloud FRS adapter; all face processing stays in the cloud service."""

import os
import tempfile
import time
from pathlib import Path

from huaweicloudsdkcore.auth.credentials import BasicCredentials
from huaweicloudsdkcore.http.formdata import FormFile
from huaweicloudsdkcore.exceptions import exceptions
from huaweicloudsdkfrs.v2 import (
    AddFacesByFileRequest,
    AddFacesByFileRequestBody,
    CreateFaceSetReq,
    CreateFaceSetRequest,
    DeleteFaceByFaceIdRequest,
    DetectFaceByFileRequest,
    DetectFaceByFileRequestBody,
    FrsClient,
    SearchFaceByFileRequest,
    SearchFaceByFileRequestBody,
)
from huaweicloudsdkfrs.v2.region.frs_region import FrsRegion

from backend.config import load_frs_settings


class HuaweiFaces:
    def __init__(self, face_set_name=None, temp_dir=None, limiter=None):
        settings = load_frs_settings()
        self.face_set_name = face_set_name or settings["face_set"]
        self.temp_dir = Path(temp_dir or "data/private")
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        ak = settings["ak"]
        sk = settings["sk"]
        if not ak or not sk:
            raise RuntimeError("请在 config.local.ini 中填写华为云 AK/SK，或设置同名环境变量")
        self.match_threshold = settings["match_threshold"]
        self.match_min_gap = settings["match_min_gap"]
        self.limiter = limiter
        self.frs_qps = int(os.getenv("FRS_QPS", "8"))
        self.client = (
            FrsClient.new_builder(FrsClient)
            .with_credentials(BasicCredentials(ak, sk))
            .with_region(FrsRegion.value_of(settings["region"]))
            .build()
        )

    def _with_file(self, photo: bytes, operation):
        # The SDK's FormFile requires a named, open file. Remove it after the call.
        with tempfile.TemporaryDirectory(dir=self.temp_dir) as directory:
            suffix = ".png" if photo.startswith(b"\x89PNG\r\n\x1a\n") else ".jpg"
            path = Path(directory) / ("face" + suffix)
            path.write_bytes(photo)
            with path.open("rb") as file:
                return operation(file)

    def create_face_set(self):
        request = CreateFaceSetRequest()
        request.body = CreateFaceSetReq(face_set_name=self.face_set_name)
        return self._call(self.client.create_face_set, request)

    def _call(self, method, request, file=None):
        for attempt in range(3):
            if file is not None:
                file.seek(0)
            if self.limiter is not None:
                self.limiter.wait_turn("frs", getattr(self, "frs_qps", 8), 1)
            try:
                return method(request)
            except exceptions.ClientRequestException as error:
                if error.error_code != "FRS.0033" or attempt == 2:
                    raise
                time.sleep(0.25 * 2 ** attempt)

    def delete(self, face_id: str):
        request = DeleteFaceByFaceIdRequest(face_set_name=self.face_set_name, face_id=face_id)
        response = self._call(self.client.delete_face_by_face_id, request)
        if response.face_number != 1:
            raise RuntimeError("FRS 未确认删除人脸")

    def enroll(self, photo: bytes, external_id: str) -> str:
        def operation(file):
            detect = DetectFaceByFileRequest()
            detect.body = DetectFaceByFileRequestBody(image_file=FormFile(file))
            found = self._call(self.client.detect_face_by_file, detect, file)
            if len(found.faces or []) != 1:
                raise ValueError("登记照必须恰好包含一张清晰人脸")
            file.seek(0)
            request = AddFacesByFileRequest()
            request.face_set_name = self.face_set_name
            request.body = AddFacesByFileRequestBody(
                image_file=FormFile(file), external_image_id=external_id, single=True
            )
            response = self._call(self.client.add_faces_by_file, request, file)
            faces = response.faces or []
            if len(faces) != 1 or not faces[0].face_id:
                raise RuntimeError("FRS 未返回有效的人脸 ID")
            return faces[0].face_id

        return self._with_file(photo, operation)

    def search(self, photo: bytes):
        def operation(file):
            request = SearchFaceByFileRequest()
            request.face_set_name = self.face_set_name
            request.body = SearchFaceByFileRequestBody(image_file=FormFile(file), top_n=2)
            response = self._call(self.client.search_face_by_file, request, file)
            faces = response.faces or []
            if not faces:
                return None, None
            best = faces[0]
            if best.similarity is None or best.similarity < self.match_threshold:
                return None, best.similarity
            if len(faces) > 1 and faces[1].similarity is not None and best.similarity - faces[1].similarity < self.match_min_gap:
                return None, best.similarity
            return best.face_id, best.similarity

        return self._with_file(photo, operation)
