import psycopg_pool

from app.config import settings

pool = psycopg_pool.ConnectionPool(
    settings.database_url,
    min_size=1,
    max_size=10,
    open=True,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS applications (
    id SERIAL PRIMARY KEY,
    student_id INTEGER REFERENCES students(id),
    full_name TEXT NOT NULL,
    program TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Submitted',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS documents (
    id SERIAL PRIMARY KEY,
    application_id INTEGER REFERENCES applications(id),
    object_key TEXT NOT NULL,
    uploaded_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_student_idx ON sessions (student_id);
CREATE INDEX IF NOT EXISTS sessions_expiry_idx ON sessions (expires_at);
"""

# Login lowercases the email before lookup, so any row written by an earlier
# build with capitals must be normalised once. Idempotent: it only touches rows
# that differ, and a second replica starting concurrently updates nothing.
# If a legacy database holds two addresses that differ only by case, this raises
# a unique violation; merge those rows manually before starting this build.
NORMALISE_EMAILS = """
UPDATE students SET email = lower(email) WHERE email <> lower(email);
"""

def init_db():
    with pool.connection() as conn:
        conn.execute(SCHEMA)
        conn.execute(NORMALISE_EMAILS)
