# Student Services Portal — Private Cloud Deployment

A containerized student services application deployed on a private Kubernetes cluster built entirely from free and open-source tools.

**Course:** Cloud Computing — Open-Ended Lab
**Repository:** https://github.com/zainababbas608-arch/student-portal-private-cloud

---

## Overview

This project designs and deploys a small but complete three-tier private cloud:

- **Application tier** — FastAPI student portal (registration, login, applications, document upload)
- **Data tier** — PostgreSQL for structured records, MinIO (S3-compatible) for document storage
- **Orchestration tier** — Docker + Kubernetes (Minikube) with scaling, load balancing, monitoring, and fault tolerance

The portal itself is intentionally simple; the focus of the lab is the cloud environment around it.

## Architecture

```
                        ┌─────────────────────────────┐
                        │        Client / Locust      │
                        └──────────────┬──────────────┘
                                       │ HTTP
                        ┌──────────────▼──────────────┐
                        │   Kubernetes Service (LB)   │
                        └───────┬─────────────┬───────┘
                                │             │
                     ┌──────────▼──┐   ┌──────▼───────┐
                     │  App Pod 1  │   │  App Pod 2   │   FastAPI + Uvicorn
                     └──────┬──────┘   └──────┬───────┘
                            │                 │
              ┌─────────────▼──────┐   ┌──────▼─────────────┐
              │  PostgreSQL        │   │  MinIO             │
              │  (StatefulSet+PVC) │   │  (Deployment+PVC)  │
              └────────────────────┘   └────────────────────┘
```

*Diagram file: `screenshots/phase12/phase12_architecture-diagram.png` (planned).*

## Technology stack

| Layer | Tool | Purpose |
|---|---|---|
| Application | FastAPI + Uvicorn | REST API, auto-generated OpenAPI docs |
| Database | PostgreSQL 16 | Students, applications, document metadata |
| Object storage | MinIO | Uploaded documents (PDF/PNG/JPEG) |
| Configuration | pydantic-settings + `.env` | No hard-coded credentials |
| Security | bcrypt | Password hashing (cost factor 12) |
| Containerization | Docker | Reproducible application image |
| Orchestration | Kubernetes (Minikube) | Deployments, Services, ConfigMaps, Secrets, PVCs |
| Monitoring | Prometheus + Grafana | Cluster and application metrics *(planned)* |
| Load testing | Locust | Capacity and scaling experiments *(planned)* |

## API endpoints

| Method | Path | Description | Status |
|---|---|---|---|
| GET | `/health` | Liveness/readiness probe target | ✅ implemented |
| GET | `/instance` | Returns container hostname (proves load balancing) | ✅ implemented |
| POST | `/register` | Create student account (bcrypt-hashed password) | ✅ implemented |
| POST | `/login` | Verify credentials | ✅ implemented |
| POST | `/applications` | Submit a service application | 🔜 planned (Day 6) |
| GET | `/applications` | List applications | 🔜 planned (Day 6) |
| POST | `/documents` | Upload a document to MinIO | 🔜 planned (Day 6) |
| GET | `/documents/{id}/url` | Presigned download URL | 🔜 planned (Day 6) |
| GET | `/status/{id}` | Application status + attached documents | 🔜 planned (Day 6) |
| GET | `/admin/stats` | Protected admin statistics (`X-Admin-Token`) | 🔜 planned (Day 6) |

Interactive API documentation is available at `/docs` while the app is running.

## Database schema

```sql
students      (id, name, email UNIQUE, password_hash, created_at)
applications  (id, student_id → students.id, full_name, program, status, created_at)
documents     (id, application_id → applications.id, object_key, uploaded_at)
```

Schema is created idempotently at application startup (`app/db.py`).

## Project structure

```
.
├── app/
│   ├── config.py          # Environment-based settings (pydantic-settings)
│   ├── db.py              # PostgreSQL connection pool + schema DDL
│   └── main.py            # FastAPI application and routes
├── k8s/                   # Kubernetes manifests (Week 2, planned)
├── docs/                  # Design notes and report material
├── screenshots/           # Time-stamped evidence, see NAMING_MAP.md
├── requirements.txt       # Pinned dependencies (pip freeze)
├── .env                   # Local secrets — NEVER committed
└── .gitignore
```

## Local development

### Prerequisites

- Python 3.13
- Docker Desktop (WSL2 backend)
- Minikube + kubectl

### Setup

```powershell
# 1. Virtual environment
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Database
docker run -d --name portal-db `
  -e POSTGRES_PASSWORD=devpass `
  -e POSTGRES_DB=portal `
  -p 5432:5432 postgres:16

# 3. Object storage (Week 1, Day 6)
docker run -d --name portal-minio `
  -p 9000:9000 -p 9001:9001 `
  -e MINIO_ROOT_USER=devadmin `
  -e MINIO_ROOT_PASSWORD=devpass123 `
  minio/minio server /data --console-address ":9001"

# 4. Configuration
#    Create .env in the project root:
#    DATABASE_URL=postgresql://postgres:devpass@localhost:5432/portal
#    MINIO_ENDPOINT=localhost:9000
#    MINIO_ACCESS_KEY=devadmin
#    MINIO_SECRET_KEY=devpass123
#    MINIO_BUCKET=documents
#    ADMIN_TOKEN=dev-admin-token

# 5. Run
uvicorn app.main:app --port 5000
```

Then open `http://localhost:5000/docs`.

## Security measures

- Passwords stored only as **bcrypt** hashes (`$2b$12$...`), verified with constant-time comparison
- Login returns an identical error for unknown email and wrong password (no account enumeration)
- All credentials supplied via environment variables / `.env` — no secrets in source code
- `.env`, `.venv/`, `__pycache__/`, and `uploads/` are git-ignored; `.env` has never been committed (verified with `git log --all --full-history -- .env`)
- Admin endpoint protected by a bearer-style header token
- Upload validation: MIME-type allow-list (PDF, PNG, JPEG) and 5 MB size cap *(planned Day 6)*

## Roadmap

| Week | Scope | Status |
|---|---|---|
| 1 | Environment, Kubernetes basics, FastAPI app, PostgreSQL, auth, MinIO storage | 🔄 in progress |
| 2 | Docker image, K8s Deployments/Services/ConfigMaps/Secrets/PVCs, 2 replicas | ⬜ planned |
| 3 | Persistence and backups, load balancing, HPA, Prometheus + Grafana | ⬜ planned |
| 4 | Locust load tests, fault-tolerance experiments, report, viva preparation | ⬜ planned |

## Evidence

All screenshots are captured as work is performed and indexed in
[`screenshots/NAMING_MAP.md`](screenshots/NAMING_MAP.md).
