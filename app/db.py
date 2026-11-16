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
"""

def init_db():
    with pool.connection() as conn:
        conn.execute(SCHEMA)