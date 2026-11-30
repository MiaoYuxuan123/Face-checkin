"""Small same-origin API and mobile web app for the course demonstration."""

import hashlib
import hmac
import logging
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import BoundedSemaphore, Lock
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from huaweicloudsdkcore.exceptions import exceptions

<<<<<<< HEAD
from backend.faces import HuaweiFaces
from backend.concurrency import BoundedWorkerPool, QueueFull, RateLimitExceeded, SQLiteRollingLimiter
=======
from backend.faces import FaceServiceBusy, HuaweiFaces, InvalidFacePhoto
>>>>>>> d19d9fc087b7b31920821041a1776fc8584ca0c0


ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
CN_TIME = timezone(timedelta(hours=8))
MAX_PHOTO_BYTES = 2 * 1024 * 1024
logger = logging.getLogger(__name__)


def timestamp():
    return datetime.now(CN_TIME).isoformat(timespec="seconds")


def password_hash(password: str, salt: bytes = None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 300_000)
    return salt.hex() + ":" + digest.hex()


def verify_password(password: str, stored: str):
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        actual = password_hash(password, bytes.fromhex(salt_hex)).split(":", 1)[1]
        return hmac.compare_digest(actual, digest_hex)
    except (ValueError, TypeError):
        return False


def validate_photo(upload: UploadFile) -> bytes:
    photo = upload.file.read(MAX_PHOTO_BYTES + 1)
    if len(photo) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "照片不能超过 2 MB")
    if photo.startswith(b"\xff\xd8\xff") or photo.startswith(b"\x89PNG\r\n\x1a\n"):
        return photo
    raise HTTPException(400, "请上传 JPG 或 PNG 人脸照片")


class LoginBody(BaseModel):
    username: str
    password: str


<<<<<<< HEAD
def create_app(db_path: Path = None, face_service=None, face_pool=None, checkin_ip_limit=None) -> FastAPI:
=======
def create_app(db_path: Path = None, face_service=None, *, demo_mode=False) -> FastAPI:
>>>>>>> d19d9fc087b7b31920821041a1776fc8584ca0c0
    app = FastAPI(title="人脸签到系统")
    db_path = Path(db_path or os.getenv("CHECKIN_DB", ROOT / "data/private/checkin.sqlite3"))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    face_slots = BoundedSemaphore(4)
    photo_changes = Lock()

    @contextmanager
    def database():
        connection = sqlite3.connect(db_path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL, student_id TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, face_id TEXT UNIQUE NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0,
            external_image_id TEXT UNIQUE NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS checkins (
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
            day TEXT NOT NULL, checked_at TEXT NOT NULL, similarity REAL NOT NULL,
            UNIQUE(user_id, day)
        );
        CREATE TABLE IF NOT EXISTS pending_face_deletions (
            face_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id)
        );
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(users)")}
        if "is_admin" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0")
        if "face_enrolled" not in columns:
            db.execute("ALTER TABLE users ADD COLUMN face_enrolled INTEGER NOT NULL DEFAULT 1")

    limiter = SQLiteRollingLimiter(db_path)
    owned_pool = face_pool is None
    face_pool = face_pool or BoundedWorkerPool(
        workers=int(os.getenv("FACE_WORKERS", "2")), backlog=int(os.getenv("FACE_BACKLOG", "8"))
    )
    if owned_pool:
        app.router.on_shutdown.append(face_pool.shutdown)
    checkin_ip_limit = checkin_ip_limit or int(os.getenv("CHECKIN_IP_LIMIT", "12"))

    def face_work(operation):
        try:
            return face_pool.run(operation)
        except QueueFull as error:
            raise HTTPException(429, "当前签到请求较多，请稍后重试", headers={"Retry-After": "3"}) from error
        except RateLimitExceeded as error:
            raise HTTPException(429, "人脸服务繁忙，请稍后重试", headers={"Retry-After": "3"}) from error
        except exceptions.ClientRequestException as error:
            if error.error_code == "FRS.0033":
                raise HTTPException(429, "人脸服务繁忙，请稍后重试", headers={"Retry-After": "3"}) from error
            raise

    def faces():
        if face_service is not None:
            return face_service
        try:
<<<<<<< HEAD
            return HuaweiFaces(temp_dir=ROOT / "data/private", limiter=limiter)
=======
            return HuaweiFaces(temp_dir=db_path.parent)
>>>>>>> d19d9fc087b7b31920821041a1776fc8584ca0c0
        except RuntimeError as error:
            raise HTTPException(503, str(error)) from error

    @contextmanager
    def face_operation(failure_message):
        if not face_slots.acquire(blocking=False):
            raise HTTPException(503, "当前请求较多，请稍后重试", headers={"Retry-After": "2"})
        try:
            yield faces()
        except InvalidFacePhoto as error:
            raise HTTPException(400, str(error)) from error
        except FaceServiceBusy as error:
            raise HTTPException(503, "人脸服务繁忙，请稍后重试", headers={"Retry-After": "2"}) from error
        except exceptions.ClientRequestException as error:
            if error.error_code == "FRS.0304":
                raise InvalidFacePhoto("照片中未检测到人脸，请上传清晰的正面人脸照片") from error
            raise HTTPException(502, failure_message) from error
        except HTTPException:
            raise
        except Exception as error:
            logger.warning("人脸服务调用失败 (%s, %s)", type(error).__name__, getattr(error, "error_code", "-"))
            raise HTTPException(502, failure_message) from error
        finally:
            face_slots.release()

    def discard_face(service, face_id):
        try:
            service.delete(face_id)
        except Exception as error:
            logger.error("清理未绑定的人脸失败 (face_id=%s, %s)", face_id, type(error).__name__)
            return False
        return True

    def current_user(request: Request):
        token = request.cookies.get("checkin_session")
        if not token:
            raise HTTPException(401, "请先登录")
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with database() as db:
            user = db.execute("""
                SELECT users.id, users.username, users.full_name, users.student_id, users.is_admin
                FROM sessions JOIN users ON users.id=sessions.user_id
                WHERE sessions.token_hash=? AND sessions.expires_at>?
            """, (token_hash, timestamp())).fetchone()
        if user is None:
            raise HTTPException(401, "登录已失效，请重新登录")
        return dict(user)

    def require_admin(request: Request):
        if not current_user(request)["is_admin"]:
            raise HTTPException(403, "需要管理员权限")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "demo_mode": demo_mode}

    @app.post("/api/register", status_code=201)
    def register(username: str = Form(), full_name: str = Form(), student_id: str = Form(),
                 password: str = Form(), photo: UploadFile = File()):
        username, full_name, student_id = username.strip(), full_name.strip(), student_id.strip()
        if not all(1 <= len(value) <= 40 for value in (username, full_name, student_id)):
            raise HTTPException(400, "姓名、学号和用户名须为 1 至 40 个字符")
        if not 8 <= len(password) <= 128:
            raise HTTPException(400, "密码须为 8 至 128 个字符")
        image = validate_photo(photo)
        with database() as db:
            existing = db.execute("SELECT id FROM users WHERE username=? OR student_id=?", (username, student_id)).fetchone()
        if existing:
            raise HTTPException(409, "用户名或学号已登记")
        external_id = uuid4().hex
<<<<<<< HEAD
        try:
            face_id = face_work(lambda: faces().enroll(image, external_id))
        except HTTPException:
            raise
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        except Exception as error:
            raise HTTPException(502, "人脸录入服务暂不可用，请稍后重试") from error
        try:
            with database() as db:
                db.execute("""INSERT INTO users
                    (username, full_name, student_id, password_hash, face_id, external_image_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (username, full_name, student_id, password_hash(password), face_id, external_id, timestamp()))
        except sqlite3.IntegrityError as error:
            raise HTTPException(409, "用户名或学号已登记") from error
=======
        with face_operation("人脸录入暂未完成，请稍后重试") as service:
            face_id = service.enroll(image, external_id)
            try:
                with database() as db:
                    db.execute("""INSERT INTO users
                        (username, full_name, student_id, password_hash, face_id, external_image_id, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (username, full_name, student_id, password_hash(password), face_id, external_id, timestamp()))
            except Exception as error:
                discard_face(service, face_id)
                if isinstance(error, sqlite3.IntegrityError):
                    raise HTTPException(409, "用户名或学号已登记") from error
                raise
>>>>>>> d19d9fc087b7b31920821041a1776fc8584ca0c0
        return {"username": username, "full_name": full_name, "student_id": student_id, "face_enrolled": True}

    @app.post("/api/login")
    def login(body: LoginBody, response: Response):
        with database() as db:
            user = db.execute("SELECT * FROM users WHERE username=?", (body.username.strip(),)).fetchone()
            if not user or not verify_password(body.password, user["password_hash"]):
                raise HTTPException(401, "用户名或密码错误")
            token = secrets.token_urlsafe(32)
            expires = (datetime.now(CN_TIME) + timedelta(days=1)).isoformat(timespec="seconds")
            db.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                       (hashlib.sha256(token.encode()).hexdigest(), user["id"], expires))
        response.set_cookie("checkin_session", token, max_age=86400, httponly=True,
                            samesite="lax", secure=os.getenv("COOKIE_SECURE") == "1")
        return {"username": user["username"], "full_name": user["full_name"]}

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        token = request.cookies.get("checkin_session")
        if token:
            with database() as db:
                db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))
        response.delete_cookie("checkin_session")
        return {"status": "logged_out"}

    @app.get("/api/me")
    def me(request: Request):
        return current_user(request)

    @app.post("/api/checkins")
    def checkin(request: Request, photo: UploadFile = File()):
        image = validate_photo(photo)
        client_ip = request.client.host if request.client else "unknown"
        ip_key = "checkin:" + hashlib.sha256(client_ip.encode()).hexdigest()
        if not limiter.try_acquire(ip_key, checkin_ip_limit, 60):
            raise HTTPException(429, "提交过于频繁，请一分钟后重试", headers={"Retry-After": "60"})
        try:
<<<<<<< HEAD
            face_id, similarity = face_work(lambda: faces().search(image))
        except HTTPException:
            raise
        except exceptions.ClientRequestException as error:
            if error.error_code == "FRS.0304":
                return {"status": "no_face", "message": "照片中未检测到人脸，请上传清晰的正面人脸照片"}
            raise HTTPException(502, "人脸检索服务暂不可用，请稍后重试") from error
        except Exception as error:
            raise HTTPException(502, "人脸检索服务暂不可用，请稍后重试") from error
=======
            with face_operation("人脸检索服务暂不可用，请稍后重试") as service:
                face_id, similarity = service.search(image)
        except InvalidFacePhoto as error:
            return {"status": "no_face", "message": str(error)}
        unmatched = {"status": "unregistered", "message": "未找到已登记人员，请联系管理员"}
>>>>>>> d19d9fc087b7b31920821041a1776fc8584ca0c0
        if not face_id:
            return unmatched
        with database() as db:
            now = timestamp()
            cursor = db.execute("""INSERT INTO checkins (user_id, day, checked_at, similarity)
                SELECT id, ?, ?, ? FROM users WHERE face_id=? AND face_enrolled=1
                ON CONFLICT(user_id, day) DO NOTHING""", (now[:10], now, similarity, face_id))
            status = "success" if cursor.rowcount else "already_checked_in"
            record = db.execute("""SELECT full_name, checked_at
                FROM checkins JOIN users ON users.id=checkins.user_id
                WHERE users.face_id=? AND users.face_enrolled=1 AND checkins.day=?""",
                (face_id, now[:10])).fetchone()
        return {"status": status, **dict(record)} if record else unmatched

    @app.get("/api/records")
    def records(request: Request):
        user = current_user(request)
        with database() as db:
            rows = db.execute("""SELECT users.full_name, users.student_id, checkins.day,
                checkins.checked_at, checkins.similarity FROM checkins
                JOIN users ON users.id=checkins.user_id
                WHERE users.id=? ORDER BY checkins.checked_at DESC""", (user["id"],)).fetchall()
        return {"records": [dict(row) for row in rows]}

    @app.get("/api/admin/records")
    def admin_records(request: Request):
        require_admin(request)
        with database() as db:
            rows = db.execute("""SELECT users.full_name, users.student_id, checkins.day,
                checkins.checked_at, checkins.similarity FROM checkins
                JOIN users ON users.id=checkins.user_id
                ORDER BY checkins.checked_at DESC LIMIT 500""").fetchall()
        return {"records": [dict(row) for row in rows]}

    @app.get("/api/admin/users")
    def admin_users(request: Request):
        require_admin(request)
        with database() as db:
            rows = db.execute("""SELECT id, username, full_name, student_id, face_enrolled, created_at,
                EXISTS(SELECT 1 FROM pending_face_deletions AS pending WHERE pending.user_id=users.id) AS cleanup_pending
                FROM users ORDER BY id DESC LIMIT 500""").fetchall()
        return {"users": [dict(row) for row in rows]}

    @app.delete("/api/admin/users/{username}")
    def delete_admin_user(username: str, request: Request):
        admin = current_user(request)
        if not admin["is_admin"]:
            raise HTTPException(403, "需要管理员权限")
<<<<<<< HEAD
        with database() as db:
            target = db.execute("SELECT id, face_id FROM users WHERE username=?", (username,)).fetchone()
            if target is None:
                raise HTTPException(404, "人员不存在")
            try:
                face_work(lambda: faces().delete(target["face_id"]))
            except HTTPException:
                raise
            except Exception as error:
                raise HTTPException(502, "云端人脸删除失败，本地记录已保留") from error
            db.execute("DELETE FROM sessions WHERE user_id=?", (target["id"],))
            db.execute("DELETE FROM checkins WHERE user_id=?", (target["id"],))
            db.execute("DELETE FROM users WHERE id=?", (target["id"],))
=======
        with face_operation("云端人脸删除失败，本地记录已保留") as service, photo_changes:
            with database() as db:
                target = db.execute("SELECT id, face_id, face_enrolled FROM users WHERE username=?", (username,)).fetchone()
                if target is None:
                    raise HTTPException(404, "人员不存在")
                pending = db.execute("SELECT face_id FROM pending_face_deletions WHERE user_id=?", (target["id"],)).fetchall()
                for row in pending:
                    service.delete(row["face_id"])
                if target["face_enrolled"]:
                    service.delete(target["face_id"])
                db.execute("DELETE FROM pending_face_deletions WHERE user_id=?", (target["id"],))
                db.execute("DELETE FROM sessions WHERE user_id=?", (target["id"],))
                db.execute("DELETE FROM checkins WHERE user_id=?", (target["id"],))
                db.execute("DELETE FROM users WHERE id=?", (target["id"],))
>>>>>>> d19d9fc087b7b31920821041a1776fc8584ca0c0
        return {"status": "deleted", "username": username}
    def update_face(user_id, image=None, *, cleanup_only=False):
        with face_operation("照片库更新未完成，请稍后重试") as service, photo_changes:
            with database() as db:
                user = db.execute("SELECT face_id, face_enrolled FROM users WHERE id=?", (user_id,)).fetchone()
            if not user:
                raise HTTPException(404, "找不到该人员")
            old_face = user["face_id"] if user["face_enrolled"] else None
            if image is None:
                external_id = new_face = None
            else:
                external_id = uuid4().hex
                new_face = service.enroll(image, external_id)
            try:
                with database() as db:
                    if new_face:
                        db.execute("""UPDATE users SET face_id=?, external_image_id=?, face_enrolled=1
                            WHERE id=?""", (new_face, external_id, user_id))
                    elif not cleanup_only:
                        db.execute("UPDATE users SET face_enrolled=0 WHERE id=?", (user_id,))
                    if not cleanup_only and old_face and old_face != new_face:
                        db.execute("INSERT OR IGNORE INTO pending_face_deletions VALUES (?, ?)", (old_face, user_id))
                    waiting = db.execute("SELECT face_id FROM pending_face_deletions WHERE user_id=?", (user_id,)).fetchall()
            except Exception:
                if new_face and new_face != old_face:
                    discard_face(service, new_face)
                raise
            cleanup_pending = False
            for row in waiting:
                face_id = row["face_id"]
                if not discard_face(service, face_id):
                    cleanup_pending = True
                    break
                with database() as db:
                    db.execute("DELETE FROM pending_face_deletions WHERE face_id=?", (face_id,))
            enrolled = bool(old_face if cleanup_only else new_face)
            return {"face_enrolled": enrolled, "cleanup_pending": cleanup_pending}

    @app.put("/api/admin/users/{user_id}/face")
    def replace_face(user_id: int, request: Request, photo: UploadFile = File()):
        require_admin(request)
        return update_face(user_id, validate_photo(photo))

    @app.delete("/api/admin/users/{user_id}/face")
    def remove_face(user_id: int, request: Request):
        require_admin(request)
        return update_face(user_id)

    @app.post("/api/admin/users/{user_id}/face/cleanup")
    def cleanup_face(user_id: int, request: Request):
        require_admin(request)
        return update_face(user_id, cleanup_only=True)

    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

    @app.get("/")
    def index():
        return FileResponse(FRONTEND / "index.html")

    return app


app = create_app()
