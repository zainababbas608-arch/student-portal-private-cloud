# Student Services Portal — Private Cloud Deployment

A containerized student services application deployed on a private Kubernetes cluster built entirely from free and open-source tools.

**Course:** Cloud Computing — Open-Ended Lab
**Repository:** https://github.com/zainababbas608-arch/student-portal-private-cloud

---

## Overview

This project designs and deploys a small but complete three-tier private cloud:

- **Application tier** — FastAPI student portal (registration, login, applications, document upload) with a server-rendered web interface at `/`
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

![Architecture diagram](screenshots/phase12/phase12_architecture-diagram.png)

*Full diagram: [`screenshots/phase12/phase12_architecture-diagram.png`](screenshots/phase12/phase12_architecture-diagram.png). It shows the request path, both application replicas, the data tier with persistent volumes, and the Prometheus/Grafana monitoring stack.*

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
| Monitoring | Prometheus + Grafana | Cluster metrics, custom overview dashboard, bottleneck analysis |
| Load testing | Locust | Capacity tests from 25 to 200 concurrent users |

## API endpoints

| Method | Path | Description | Status |
|---|---|---|---|
| GET | `/` | Student-facing web interface (Jinja page + vanilla JS) | ✅ implemented |
| GET | `/api` | Service metadata and links | ✅ implemented |
| GET | `/health` | Liveness/readiness probe target | ✅ implemented |
| GET | `/instance` | Returns container hostname (proves load balancing) | ✅ implemented |
| POST | `/register` | Create student account (bcrypt-hashed password) | ✅ implemented |
| POST | `/login` | Verify credentials | ✅ implemented |
| POST | `/applications` | Submit a service application | ✅ implemented |
| GET | `/applications` | List applications (optional `?student_id=`) | ✅ implemented |
| POST | `/documents` | Upload a document to MinIO (PDF/PNG/JPEG, ≤5 MB) | ✅ implemented |
| GET | `/documents/{id}/url` | Presigned download URL (1 hour) | ✅ implemented |
| GET | `/documents/{id}/download` | Stream a document through the portal (works without exposing MinIO) | ✅ implemented |
| GET | `/status/{id}` | Application status + attached documents | ✅ implemented |
| GET | `/admin/stats` | Protected admin statistics (`X-Admin-Token`) | ✅ implemented |

Interactive API documentation is available at `/docs` while the app is running.

## Web interface

![Student portal UI](docs/portal-ui.png)

The application serves a student-facing interface at `http://localhost:8080/` (or the
Service address). It is a single Jinja-rendered page with plain HTML/CSS/JavaScript —
no separate frontend server, build step or CDN dependency.

It covers the complete student flow against the same JSON API:

- create an account (bcrypt hashing on the server) and sign in
- submit a programme application and see the status badge
- list the signed-in student's applications
- upload a PDF/PNG/JPEG document to an application
- open an uploaded document through the portal

The browser stores only the student id, name and email in `localStorage`; the password is
never stored client-side. Document downloads are streamed by
`GET /documents/{id}/download` so they work through the Service without exposing MinIO.
The Swagger UI at `/docs` remains available for the API-level demonstration.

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
│   ├── config.py           # Environment-based settings (pydantic-settings)
│   ├── db.py               # PostgreSQL connection pool + schema DDL
│   ├── storage.py          # MinIO client: bucket, upload, download, presigned URLs
│   ├── templates/          # Jinja page for the student interface
│   ├── static/             # CSS and vanilla JavaScript for the interface
│   └── main.py             # FastAPI application and routes
├── k8s/
│   ├── postgres.yaml       # Headless Service + StatefulSet + volumeClaimTemplates
│   ├── minio.yaml          # PVC + Deployment + Service
│   ├── app-deployment.yaml # 2 replicas, probes, resources, env from ConfigMap/Secret
│   └── app-service.yaml    # NodePort Service (80 → 30080)
├── scripts/
│   └── seed.py             # Demo students + applications
├── loadtest/
│   └── locustfile.py       # Locust task mix used for all load tests
├── docs/
│   ├── REPORT.md           # Full project report
│   ├── REPORT.docx         # Word version of the report
│   └── checklist.md        # Final submission/demo checklist
├── screenshots/            # Evidence, indexed in screenshots/NAMING_MAP.md
├── Dockerfile              # Multi-stage build
├── .dockerignore
├── requirements.txt        # Pinned dependencies (pip freeze)
├── .env                    # Local secrets — NEVER committed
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

# 3. Object storage (S3-compatible API on :9000)
#    MinIO withdrew its community images from Docker Hub in 2025 and no longer
#    ships the browser console, so a pinned Bitnami Legacy build is used.
#    Storage is verified through the S3 API (Python SDK / presigned URLs).
docker run -d --name portal-minio `
  -p 9000:9000 -p 9001:9001 `
  -e MINIO_ROOT_USER=devadmin `
  -e MINIO_ROOT_PASSWORD=devpass123 `
  -v portal-minio-data:/bitnami/minio/data `
  bitnamilegacy/minio:2025.7.23-debian-12-r5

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

## Kubernetes deployment (Minikube)

```powershell
# 1. Build the image and make it visible inside the cluster
docker build -t student-portal:1.0 .
minikube image load student-portal:1.0

# 2. Configuration and secrets (imperative — never committed to git)
kubectl create configmap portal-config `
  --from-literal=MINIO_ENDPOINT=minio:9000 `
  --from-literal=MINIO_BUCKET=documents `
  --from-literal=PORT=5000

kubectl create secret generic portal-secrets `
  --from-literal=DATABASE_URL=postgresql://postgres:devpass@postgres:5432/portal `
  --from-literal=MINIO_ACCESS_KEY=devadmin `
  --from-literal=MINIO_SECRET_KEY=devpass123 `
  --from-literal=ADMIN_TOKEN=dev-admin-token

kubectl create secret generic postgres-secret --from-literal=POSTGRES_PASSWORD=devpass
kubectl create secret generic minio-secret `
  --from-literal=MINIO_ROOT_USER=devadmin `
  --from-literal=MINIO_ROOT_PASSWORD=devpass123

# 3. Apply in dependency order (data tier first)
kubectl apply -f k8s/postgres.yaml
kubectl apply -f k8s/minio.yaml
kubectl rollout status statefulset/postgres --timeout=180s
kubectl rollout status deployment/minio --timeout=180s

kubectl apply -f k8s/app-deployment.yaml
kubectl apply -f k8s/app-service.yaml
kubectl rollout status deployment/student-portal --timeout=180s

# 4. Reach the application
kubectl port-forward svc/student-portal 8080:80
# or: minikube service student-portal --url
```

> **NodePort note:** on this workstation the Minikube Docker driver does not expose
> NodePort 30080 to the host. Service-level checks are therefore performed through
> `kubectl port-forward` or from inside the cluster (for example from the Locust pod)
> using the Service DNS name `http://student-portal`. This is a driver limitation, not
> an application or manifest problem.

Deployed objects:

| Object | Kind | Notes |
|---|---|---|
| `student-portal` | Deployment, 2 replicas | liveness/readiness probes on `/health`, 100m/128Mi requests, 500m/512Mi limits |
| `student-portal` | Service, NodePort | port 80 → 30080, round-robin across ready pods |
| `postgres` | StatefulSet + headless Service | 1 replica, 1 Gi PVC (`data-postgres-0`), `pg_isready` readiness probe |
| `minio` | Deployment + PVC + ClusterIP Service | 1 Gi PVC, `/minio/health/ready` probe, Recreate strategy |

Scaling:

```powershell
kubectl scale deployment student-portal --replicas=3
kubectl get pods -o wide

# Horizontal Pod Autoscaler (2–5 replicas at 60 % CPU)
kubectl autoscale deployment student-portal --cpu-percent=60 --min=2 --max=5
kubectl get hpa
```

## Monitoring

The `kube-prometheus-stack` Helm release provides Prometheus, Grafana, node-exporter and
kube-state-metrics in the `monitoring` namespace:

```powershell
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace

kubectl port-forward svc/monitoring-grafana -n monitoring 3000:80
kubectl port-forward svc/monitoring-kube-prometheus-prometheus -n monitoring 9090:9090
```

A custom dashboard, **Student Portal — Cluster Overview**, shows pod count, available
replicas, CPU and memory as a percentage of requests, and a request-rate proxy. The
application does not expose `/metrics`, so request rate is derived from container
network receive packets per second and is labelled as a proxy.

Under a CPU stress load, the application pods reached **92.5 % of their CPU requests
but only 18.5 % of their limits** (peak strip: 97.1 % vs 19.4 %). CPU requests are the
binding constraint, which explains the latency growth in the load tests.

## Load testing

```powershell
kubectl create deployment locust --image=locustio/locust:latest
kubectl cp loadtest/locustfile.py default/<locust-pod>:/mnt/locust/locustfile.py
kubectl port-forward pod/<locust-pod> 8089:8089
# open http://localhost:8089, host = http://student-portal
```

Measured results (task mix: `/health` 5, `/applications` 3, `/instance` 2, `/status/1` 1):

| Users | RPS | Requests | Failures | Median | p95 | p99 |
|---|---|---|---|---|---|---|
| 25 | 12.4 | 1,398 | 1 (0.07 %) | 5 ms | 9 ms | 31 ms |
| 50 | 24.6 | 5,384 | 0 | 7 ms | 19 ms | 45 ms |
| 100 | 48.9 | 10,084 | 0 | 7 ms | 20 ms | 120 ms |
| 200 | 99.1 | 16,515 | 0 | 7 ms | 52 ms | 190 ms |

200 users is the maximum stable load actually tested; no higher figure is claimed.
Throughput scales almost linearly with users while median latency stays at 6–7 ms.
The full discussion is in [`docs/REPORT.md`](docs/REPORT.md), and the submission
checklist is in [`docs/checklist.md`](docs/checklist.md).


## Security measures

- Passwords stored only as **bcrypt** hashes (`$2b$12$...`), verified with constant-time comparison
- Login returns an identical error for unknown email and wrong password (no account enumeration)
- All credentials supplied via environment variables / `.env` — no secrets in source code
- `.env`, `.venv/`, `__pycache__/`, and `uploads/` are git-ignored; `.env` has never been committed (verified with `git log --all --full-history -- .env`)
- Admin endpoint protected by a bearer-style header token (`X-Admin-Token`)
- Upload validation: MIME-type allow-list (PDF, PNG, JPEG) and 5 MB size cap
- Kubernetes credentials injected from `ConfigMap`/`Secret` objects — no secret material in manifests or git
- Document downloads via time-limited presigned URLs, not public bucket access

## Roadmap

| Week | Scope | Status |
|---|---|---|
| 1 | Environment, Kubernetes basics, FastAPI app, PostgreSQL, auth, MinIO storage | ✅ complete |
| 2 | Docker image, K8s Deployments/Services/ConfigMaps/Secrets/PVCs, 2 replicas | ✅ complete |
| 3 | Persistence and backups, load balancing, HPA, Prometheus + Grafana | ✅ complete |
| 4 | Locust load tests, fault-tolerance experiments, report, viva preparation | ✅ complete |

## Evidence

All screenshots are captured as work is performed and indexed in
[`screenshots/NAMING_MAP.md`](screenshots/NAMING_MAP.md).
