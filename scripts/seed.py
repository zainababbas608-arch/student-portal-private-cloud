import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bcrypt

from app.db import init_db, pool

DEMO = [
    ("Ayesha Khan", "ayesha@example.com", "BSc Computer Science"),
    ("Bilal Ahmed", "bilal@example.com", "BSc Software Engineering"),
]

init_db()

with pool.connection() as conn:
    if conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]:
        print("Applications already present — skipping seed.")
        sys.exit(0)

    for name, email, program in DEMO:
        row = conn.execute(
            "SELECT id FROM students WHERE email = %s", (email,)
        ).fetchone()
        if row:
            sid = row[0]
        else:
            h = bcrypt.hashpw(b"Password123!", bcrypt.gensalt()).decode()
            sid = conn.execute(
                "INSERT INTO students (name, email, password_hash) VALUES (%s, %s, %s) RETURNING id",
                (name, email, h),
            ).fetchone()[0]
        conn.execute(
            "INSERT INTO applications (student_id, full_name, program) VALUES (%s, %s, %s)",
            (sid, name, program),
        )

print("Seed complete.")
pool.close()
