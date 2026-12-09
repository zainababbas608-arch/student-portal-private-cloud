import os
import socket
import uuid
from contextlib import asynccontextmanager

import bcrypt
import psycopg
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from minio.error import S3Error
from pydantic import BaseModel, EmailStr

from app.auth import (
    SESSION_SECONDS,
    bearer_token,
    create_session,
    current_student,
    require_admin,
    revoke_session,
)
from app.config import settings
from app.db import init_db, pool
from app.storage import ensure_bucket, get_bytes, presigned_url, upload_bytes


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        ensure_bucket()
    except Exception as exc:  # keep app up even if storage is briefly unavailable
        print(f"WARNING: MinIO not reachable at startup: {exc}")
    yield
    pool.close()


app = FastAPI(lifespan=lifespan)
HOSTNAME = socket.gethostname()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ApplicationIn(BaseModel):
    full_name: str
    program: str
    # Accepted for backwards compatibility only; it must match the token owner.
    student_id: int | None = None


def _session_response(student_id: int, name: str, email: str) -> dict:
    return {
        "token": create_session(student_id),
        "token_type": "bearer",
        "expires_in": SESSION_SECONDS,
        "student": {"id": student_id, "name": name, "email": email},
    }


@app.get("/", response_class=HTMLResponse)
def ui(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/api")
def root():
    return {"service": "student-portal", "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/instance")
def instance():
    return {"instance": HOSTNAME}


@app.post("/register", status_code=201)
def register(payload: RegisterIn):
    if len(payload.password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")
    if len(payload.password.encode()) > 72:
        raise HTTPException(400, "Password must be at most 72 bytes")
    email = payload.email.lower()
    pw_hash = bcrypt.hashpw(payload.password.encode(), bcrypt.gensalt()).decode()
    try:
        with pool.connection() as conn:
            row = conn.execute(
                "INSERT INTO students (name, email, password_hash) VALUES (%s, %s, %s) "
                "RETURNING id, name, email",
                (payload.name, email, pw_hash),
            ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Email already registered")
    return _session_response(row[0], row[1], row[2])


# bcrypt hash of a value nobody knows. Verified when the email does not exist so
# a failed login costs the same time whether or not the account is registered.
_DUMMY_HASH = (
    b"$2b$12$CGyS8EAmZoehh4XDyL4FUOr3dspA1iqolS3bztsg/ZOalQatYmMTW"
)


@app.post("/login")
def login(payload: LoginIn):
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash FROM students WHERE email = %s",
            (payload.email.lower(),),
        ).fetchone()

    password = payload.password.encode()
    if len(password) > 72:
        # Registration rejects >72 bytes, so no stored password can match. Still
        # run one bcrypt check so a long password is not an oracle by timing.
        bcrypt.checkpw(b"invalid-password", _DUMMY_HASH)
        raise HTTPException(401, "Invalid email or password")

    stored = row[3].encode() if row else _DUMMY_HASH
    matched = bcrypt.checkpw(password, stored)
    if not row or not matched:
        raise HTTPException(401, "Invalid email or password")
    return _session_response(row[0], row[1], row[2])


@app.get("/me")
def me(student: dict = Depends(current_student)):
    return student


@app.post("/logout")
def logout(token: str = Depends(bearer_token)):
    revoke_session(token)
    return {"message": "Session ended"}


@app.post("/applications", status_code=201)
def create_application(payload: ApplicationIn, student: dict = Depends(current_student)):
    if payload.student_id is not None and payload.student_id != student["id"]:
        raise HTTPException(403, "Cannot create an application for another student")
    with pool.connection() as conn:
        row = conn.execute(
            "INSERT INTO applications (student_id, full_name, program) "
            "VALUES (%s, %s, %s) RETURNING id, status",
            (student["id"], payload.full_name, payload.program),
        ).fetchone()
    return {"application_id": row[0], "status": row[1]}


@app.get("/applications")
def list_applications(
    student_id: int | None = None,
    student: dict = Depends(current_student),
):
    if student_id is not None and student_id != student["id"]:
        raise HTTPException(403, "Cannot list another student's applications")
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT id, student_id, full_name, program, status, created_at "
            "FROM applications WHERE student_id = %s ORDER BY id",
            (student["id"],),
        ).fetchall()
    return [
        {"id": r[0], "student_id": r[1], "full_name": r[2],
         "program": r[3], "status": r[4], "created_at": r[5]}
        for r in rows
    ]


ALLOWED_TYPES = {"application/pdf", "image/png", "image/jpeg"}
MAX_SIZE = 5 * 1024 * 1024  # 5 MB

# (prefix, mime, extension) — the type is taken from the bytes, not from the request.
MAGIC_PREFIXES = (
    (b"%PDF-", "application/pdf", "pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
)


def detect_file_type(data: bytes) -> tuple[str, str] | None:
    for prefix, mime, ext in MAGIC_PREFIXES:
        if data.startswith(prefix):
            return mime, ext
    return None


@app.post("/documents", status_code=201)
def upload_document(
    application_id: int = Form(...),
    file: UploadFile = File(...),
    student: dict = Depends(current_student),
):
    with pool.connection() as conn:
        owned = conn.execute(
            "SELECT 1 FROM applications WHERE id = %s AND student_id = %s",
            (application_id, student["id"]),
        ).fetchone()
    if not owned:
        # 404 rather than 403 so IDs cannot be probed.
        raise HTTPException(404, "Application not found")

    # Read one byte past the limit: a larger file is rejected without ever
    # holding it in memory (the upload is spooled to disk by Starlette).
    data = file.file.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "File exceeds 5 MB limit")

    detected = detect_file_type(data)
    if not detected:
        raise HTTPException(415, "Unsupported file: expected PDF, PNG or JPEG")
    detected_type, ext = detected
    declared = (file.content_type or "").lower()
    if declared in ALLOWED_TYPES and declared != detected_type:
        raise HTTPException(400, "Declared content type does not match file contents")

    safe_name = os.path.basename(file.filename or f"upload.{ext}").replace('"', "")
    object_key = f"applications/{application_id}/{uuid.uuid4().hex}_{safe_name}"

    try:
        upload_bytes(object_key, data, detected_type)
    except S3Error as exc:
        raise HTTPException(502, f"Storage error: {exc.code}")

    with pool.connection() as conn:
        row = conn.execute(
            "INSERT INTO documents (application_id, object_key) VALUES (%s, %s) RETURNING id",
            (application_id, object_key),
        ).fetchone()

    return {
        "document_id": row[0],
        "application_id": application_id,
        "object_key": object_key,
        "content_type": detected_type,
        "size_bytes": len(data),
    }


def _owned_document(conn, document_id: int, student_id: int):
    return conn.execute(
        "SELECT d.object_key FROM documents d "
        "JOIN applications a ON a.id = d.application_id "
        "WHERE d.id = %s AND a.student_id = %s",
        (document_id, student_id),
    ).fetchone()


@app.get("/documents/{document_id}/url")
def document_url(document_id: int, student: dict = Depends(current_student)):
    with pool.connection() as conn:
        row = _owned_document(conn, document_id, student["id"])
    if not row:
        raise HTTPException(404, "Document not found")
    return {"url": presigned_url(row[0])}


@app.get("/documents/{document_id}/download")
def download_document(document_id: int, student: dict = Depends(current_student)):
    """Stream a document through the portal so MinIO itself is never exposed."""
    with pool.connection() as conn:
        row = _owned_document(conn, document_id, student["id"])
    if not row:
        raise HTTPException(404, "Document not found")
    try:
        data, content_type = get_bytes(row[0])
    except S3Error as exc:
        raise HTTPException(502, f"Storage error: {exc.code}")
    filename = os.path.basename(row[0]).replace('"', "")
    return Response(
        content=data,
        media_type=content_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.get("/status/{application_id}")
def application_status(application_id: int, student: dict = Depends(current_student)):
    with pool.connection() as conn:
        app_row = conn.execute(
            "SELECT id, status, program, created_at FROM applications "
            "WHERE id = %s AND student_id = %s",
            (application_id, student["id"]),
        ).fetchone()
        if not app_row:
            raise HTTPException(404, "Application not found")
        docs = conn.execute(
            "SELECT id, object_key, uploaded_at FROM documents "
            "WHERE application_id = %s ORDER BY id",
            (application_id,),
        ).fetchall()
    return {
        "application_id": app_row[0],
        "status": app_row[1],
        "program": app_row[2],
        "submitted_at": app_row[3],
        "documents": [
            {"id": d[0], "object_key": d[1], "uploaded_at": d[2]} for d in docs
        ],
    }


@app.get("/admin/stats")
def admin_stats(_: None = Depends(require_admin)):
    with pool.connection() as conn:
        students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        apps = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    return {"students": students, "applications": apps, "documents": docs}
