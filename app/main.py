import os
import socket
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta

import bcrypt
import psycopg
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from minio.error import S3Error
from pydantic import BaseModel, EmailStr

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

class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class ApplicationIn(BaseModel):
    student_id: int
    full_name: str
    program: str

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
    pw_hash = bcrypt.hashpw(payload.password.encode(), bcrypt.gensalt()).decode()
    try:
        with pool.connection() as conn:
            row = conn.execute(
                "INSERT INTO students (name, email, password_hash) VALUES (%s, %s, %s) RETURNING id, name, email",
                (payload.name, payload.email, pw_hash),
            ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Email already registered")
    return {"id": row[0], "name": row[1], "email": row[2], "message": "Registration successful"}

@app.post("/login")
def login(payload: LoginIn):
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT id, password_hash FROM students WHERE email = %s",
            (payload.email,),
        ).fetchone()
    if not row or not bcrypt.checkpw(payload.password.encode(), row[1].encode()):
        raise HTTPException(401, "Invalid email or password")
    return {"student_id": row[0], "message": "Login successful"}

@app.post("/applications", status_code=201)
def create_application(payload: ApplicationIn):
    with pool.connection() as conn:
        student = conn.execute(
            "SELECT 1 FROM students WHERE id = %s", (payload.student_id,)
        ).fetchone()
        if not student:
            raise HTTPException(404, "Student not found")
        row = conn.execute(
            "INSERT INTO applications (student_id, full_name, program) "
            "VALUES (%s, %s, %s) RETURNING id, status",
            (payload.student_id, payload.full_name, payload.program),
        ).fetchone()
    return {"application_id": row[0], "status": row[1]}

@app.get("/applications")
def list_applications(student_id: int | None = None):
    with pool.connection() as conn:
        if student_id is not None:
            rows = conn.execute(
                "SELECT id, student_id, full_name, program, status, created_at "
                "FROM applications WHERE student_id = %s ORDER BY id",
                (student_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, student_id, full_name, program, status, created_at "
                "FROM applications ORDER BY id"
            ).fetchall()
    return [
        {"id": r[0], "student_id": r[1], "full_name": r[2],
         "program": r[3], "status": r[4], "created_at": r[5]}
        for r in rows
    ]

ALLOWED_TYPES = {"application/pdf", "image/png", "image/jpeg"}
MAX_SIZE = 5 * 1024 * 1024  # 5 MB

@app.post("/documents", status_code=201)
def upload_document(
    application_id: int = Form(...),
    file: UploadFile = File(...),
):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(400, f"Unsupported file type: {file.content_type}")

    data = file.file.read()
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "File exceeds 5 MB limit")

    with pool.connection() as conn:
        exists = conn.execute(
            "SELECT 1 FROM applications WHERE id = %s", (application_id,)
        ).fetchone()
    if not exists:
        raise HTTPException(404, "Application not found")

    safe_name = os.path.basename(file.filename or "upload")
    object_key = f"applications/{application_id}/{uuid.uuid4().hex}_{safe_name}"

    try:
        upload_bytes(object_key, data, file.content_type)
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
        "size_bytes": len(data),
    }

@app.get("/documents/{document_id}/url")
def document_url(document_id: int):
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT object_key FROM documents WHERE id = %s", (document_id,)
        ).fetchone()
    if not row:
        raise HTTPException(404, "Document not found")
    return {"url": presigned_url(row[0])}


@app.get("/documents/{document_id}/download")
def download_document(document_id: int):
    """Stream a document through the portal so it works without exposing MinIO."""
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT object_key FROM documents WHERE id = %s", (document_id,)
        ).fetchone()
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
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )

@app.get("/status/{application_id}")
def application_status(application_id: int):
    with pool.connection() as conn:
        app_row = conn.execute(
            "SELECT id, status, program, created_at FROM applications WHERE id = %s",
            (application_id,),
        ).fetchone()
        if not app_row:
            raise HTTPException(404, "Application not found")
        docs = conn.execute(
            "SELECT id, object_key, uploaded_at FROM documents WHERE application_id = %s ORDER BY id",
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
def admin_stats(x_admin_token: str = Header(default="")):
    if x_admin_token != settings.admin_token:
        raise HTTPException(401, "Invalid admin token")
    with pool.connection() as conn:
        students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        apps = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    return {"students": students, "applications": apps, "documents": docs}