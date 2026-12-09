import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.db import pool

bearer_scheme = HTTPBearer(auto_error=False)

SESSION_HOURS = 12
SESSION_SECONDS = SESSION_HOURS * 3600


def _digest(token: str) -> str:
    """Store only a SHA-256 digest, so a database leak does not expose live tokens."""
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(student_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    with pool.connection() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= NOW()")
        conn.execute(
            "INSERT INTO sessions (token_hash, student_id, expires_at) VALUES (%s, %s, %s)",
            (_digest(token), student_id, expires_at),
        )
    return token


def revoke_session(token: str) -> None:
    with pool.connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", (_digest(token),))


def bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials.strip()
    ):
        raise HTTPException(
            401,
            "Missing or malformed Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials.strip()


def current_student(token: str = Depends(bearer_token)) -> dict:
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT s.id, s.name, s.email FROM sessions t "
            "JOIN students s ON s.id = t.student_id "
            "WHERE t.token_hash = %s AND t.expires_at > NOW()",
            (_digest(token),),
        ).fetchone()
    if not row:
        raise HTTPException(
            401,
            "Invalid or expired session token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"id": row[0], "name": row[1], "email": row[2]}


def require_admin(x_admin_token: str = Header(default="")) -> None:
    expected = settings.admin_token.encode()
    supplied = x_admin_token.encode()
    # compare_digest avoids leaking the token length/prefix through timing.
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(401, "Invalid admin token")
