import socket
from contextlib import asynccontextmanager

import bcrypt
import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr

from app.config import settings
from app.db import init_db, pool

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(lifespan=lifespan)
HOSTNAME = socket.gethostname()

class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    password: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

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