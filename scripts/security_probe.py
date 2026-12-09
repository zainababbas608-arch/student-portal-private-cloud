"""Authorization probe for the deployed portal.

Creates two independent students, then verifies that one cannot read or write
the other's data, that MIME sniffing is enforced, that the admin token is
checked, and that logout revokes the session.

Usage (with `kubectl port-forward svc/student-portal 8080:80` running):

    $env:PORTAL_ADMIN_TOKEN = "<admin token>"   # optional; skips the 200 check
    python scripts/security_probe.py

Exit code 0 means every check passed.
"""

import os
import sys
import time

import requests

BASE = os.environ.get("PORTAL_BASE", "http://localhost:8080").rstrip("/")
ADMIN = os.environ.get("PORTAL_ADMIN_TOKEN", "")
STAMP = int(time.time())
A_EMAIL = f"probe.a.{STAMP}@example.com"
B_EMAIL = f"probe.b.{STAMP}@example.com"
PASSWORD = "probe-pass-123"

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


def register(email, name):
    return requests.post(
        f"{BASE}/register",
        json={"name": name, "email": email, "password": PASSWORD},
        timeout=15,
    )


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def main() -> int:
    a = register(A_EMAIL, "Probe A")
    b = register(B_EMAIL, "Probe B")
    check("register A", a.status_code == 201, str(a.status_code))
    check("register B", b.status_code == 201, str(b.status_code))
    if a.status_code != 201 or b.status_code != 201:
        return 1

    a_token = a.json()["token"]
    b_token = b.json()["token"]
    a_id = a.json()["student"]["id"]

    app_a = requests.post(
        f"{BASE}/applications",
        headers=auth(a_token),
        json={"full_name": "Probe A", "program": "BSc Computer Science"},
        timeout=15,
    )
    check("A creates application", app_a.status_code == 201, str(app_a.status_code))
    app_a_id = app_a.json()["application_id"]

    # A 1x1 PNG: the bytes are what the upload check must trust.
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
        b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    doc_a = requests.post(
        f"{BASE}/documents",
        headers=auth(a_token),
        data={"application_id": app_a_id},
        files={"file": ("pixel.png", png, "image/png")},
        timeout=15,
    )
    check("A uploads a document", doc_a.status_code == 201, str(doc_a.status_code))
    doc_a_id = doc_a.json()["document_id"]

    # 1. No token at all.
    for path in ("/applications", f"/status/{app_a_id}", "/me",
                 f"/documents/{doc_a_id}/download"):
        response = requests.get(f"{BASE}{path}", timeout=15)
        check(f"anonymous {path} -> 401", response.status_code == 401,
              str(response.status_code))

    # 2. B cannot read or write A's data.
    response = requests.get(f"{BASE}/applications", headers=auth(b_token), timeout=15)
    check(
        "B's list hides A's application",
        response.status_code == 200 and all(r["student_id"] != a_id for r in response.json()),
    )
    response = requests.get(
        f"{BASE}/applications", headers=auth(b_token), params={"student_id": a_id}, timeout=15
    )
    check("B cannot filter by A's student_id -> 403", response.status_code == 403,
          str(response.status_code))
    response = requests.get(f"{BASE}/status/{app_a_id}", headers=auth(b_token), timeout=15)
    check("B cannot read A's application status -> 404", response.status_code == 404,
          str(response.status_code))
    response = requests.get(f"{BASE}/documents/{doc_a_id}/download",
                            headers=auth(b_token), timeout=15)
    check("B cannot download A's document -> 404", response.status_code == 404,
          str(response.status_code))
    response = requests.get(f"{BASE}/documents/{doc_a_id}/url",
                            headers=auth(b_token), timeout=15)
    check("B cannot get a presigned URL for A's document -> 404",
          response.status_code == 404, str(response.status_code))
    response = requests.post(
        f"{BASE}/applications",
        headers=auth(b_token),
        json={"full_name": "Forged", "program": "BSc Data Science", "student_id": a_id},
        timeout=15,
    )
    check("B cannot submit an application as A -> 403", response.status_code == 403,
          str(response.status_code))
    response = requests.post(
        f"{BASE}/documents",
        headers=auth(b_token),
        data={"application_id": app_a_id},
        files={"file": ("pixel.png", png, "image/png")},
        timeout=15,
    )
    check("B cannot upload to A's application -> 404", response.status_code == 404,
          str(response.status_code))

    # 3. Upload validation looks at the bytes, not the declared type.
    response = requests.post(
        f"{BASE}/documents",
        headers=auth(a_token),
        data={"application_id": app_a_id},
        files={"file": ("evil.png", b"<html><script>alert(1)</script></html>", "image/png")},
        timeout=15,
    )
    check("HTML bytes declared as image/png -> 415", response.status_code == 415,
          str(response.status_code))
    response = requests.post(
        f"{BASE}/documents",
        headers=auth(a_token),
        data={"application_id": app_a_id},
        files={"file": ("mislabelled.png", png, "application/pdf")},
        timeout=15,
    )
    check("PNG bytes declared as application/pdf -> 400", response.status_code == 400,
          str(response.status_code))
    response = requests.post(
        f"{BASE}/documents",
        headers=auth(a_token),
        data={"application_id": app_a_id},
        files={"file": ("pixel.png", png, "application/octet-stream")},
        timeout=15,
    )
    check("detected type overrides octet-stream -> 201", response.status_code == 201,
          str(response.status_code))
    oversized = requests.post(
        f"{BASE}/documents",
        headers=auth(a_token),
        data={"application_id": app_a_id},
        files={"file": ("big.png", png + b"\x00" * (5 * 1024 * 1024), "image/png")},
        timeout=30,
    )
    check("upload larger than 5 MB -> 413", oversized.status_code == 413,
          str(oversized.status_code))

    # 4. Emails are case-insensitive, including rows stored with capitals.
    mixed = requests.post(
        f"{BASE}/register",
        json={"name": "Probe Mixed", "email": f"Probe.Mixed.{STAMP}@Example.COM",
              "password": PASSWORD},
        timeout=15,
    )
    login = requests.post(
        f"{BASE}/login",
        json={"email": f"probe.mixed.{STAMP}@example.com", "password": PASSWORD},
        timeout=15,
    )
    check("mixed-case registration logs in lowercase",
          mixed.status_code == 201 and login.status_code == 200,
          f"{mixed.status_code}/{login.status_code}")

    # 5. Admin token comparison and rejection.
    response = requests.get(f"{BASE}/admin/stats", timeout=15)
    check("admin without token -> 401", response.status_code == 401,
          str(response.status_code))
    response = requests.get(f"{BASE}/admin/stats",
                            headers={"X-Admin-Token": "wrong-token"}, timeout=15)
    check("admin with wrong token -> 401", response.status_code == 401,
          str(response.status_code))
    if ADMIN:
        response = requests.get(f"{BASE}/admin/stats",
                                headers={"X-Admin-Token": ADMIN}, timeout=15)
        check("admin with correct token -> 200", response.status_code == 200,
              str(response.status_code))
    else:
        check("admin with correct token -> 200", False,
              "PORTAL_ADMIN_TOKEN not set")

    # 6. Logout revokes the token server-side.
    response = requests.post(f"{BASE}/logout", headers=auth(a_token), timeout=15)
    check("A logs out -> 200", response.status_code == 200, str(response.status_code))
    response = requests.get(f"{BASE}/me", headers=auth(a_token), timeout=15)
    check("A's token works no more -> 401", response.status_code == 401,
          str(response.status_code))
    response = requests.get(f"{BASE}/me", headers=auth(b_token), timeout=15)
    check("B's token still valid -> 200", response.status_code == 200,
          str(response.status_code))

    # 7. Nothing sensitive is echoed back.
    check("register response contains no password",
          PASSWORD not in str(a.json()) and "token" in a.json())

    failed = [name for name, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    if failed:
        print("FAILED:", failed)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
