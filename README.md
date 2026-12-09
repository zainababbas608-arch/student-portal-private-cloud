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
| Configuration | pydantic-settings + `.env` | Required values, no fallback credentials |
| Security | bcrypt + opaque session tokens | Password hashing (cost 12), bearer-token authorization on every data endpoint |
| Containerization | Docker | Reproducible application image |
| Orchestration | Kubernetes (Minikube) | Deployments, Services, ConfigMaps, Secrets, PVCs |
| Monitoring | Prometheus + Grafana | Cluster metrics, custom overview dashboard, bottleneck analysis |
| Load testing | Locust | Capacity tests from 25 to 200 concurrent users |

## API endpoints

| Method | Path | Description | Access |
|---|---|---|---|
| GET | `/` | Student-facing web interface (Jinja page + vanilla JS) | public |
| GET | `/api` | Service metadata and links | public |
| GET | `/health` | Liveness/readiness probe target | public |
| GET | `/instance` | Returns container hostname (proves load balancing) | public |
| POST | `/register` | Create account (bcrypt-hashed password), returns a session token | public |
| POST | `/login` | Verify credentials, returns a session token | public |
| GET | `/me` | The student resolved from the bearer token | bearer |
| POST | `/logout` | Revoke the current session server-side | bearer |
| POST | `/applications` | Submit an application for the token owner | bearer |
| GET | `/applications` | List the token owner's applications | bearer |
| POST | `/documents` | Upload a document (bytes sniffed as PDF/PNG/JPEG, ≤5 MB) | bearer + owner |
| GET | `/documents/{id}/url` | Presigned download URL (1 hour) | bearer + owner |
| GET | `/documents/{id}/download` | Stream a document through the portal (MinIO stays private) | bearer + owner |
| GET | `/status/{id}` | Application status + attached documents | bearer + owner |
| GET | `/admin/stats` | Aggregate counts | `X-Admin-Token` |

Send the token as `Authorization: Bearer <token>`. Request bodies and query
strings never decide whose data is returned: the token does, and a mismatched
`student_id` is rejected with `403`. Another student's application or document
returns `404` so ids cannot be probed.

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

The browser stores the session bearer token plus the student id, name and email in
`localStorage`; the password is never stored client-side. The token is sent on every
request, expires after 12 hours and is deleted server-side on sign-out. Downloads are
streamed by `GET /documents/{id}/download` (with the token) so they work through the
Service without exposing MinIO. The Swagger UI at `/docs` remains available for the
API-level demonstration: use `POST /login`, copy the returned token, then click
**Authorize** and paste it.

## Database schema

```sql
students      (id, name, email UNIQUE, password_hash, created_at)
applications  (id, student_id → students.id, full_name, program, status, created_at)
documents     (id, application_id → applications.id, object_key, uploaded_at)
sessions      (token_hash PK, student_id → students.id, created_at, expires_at)
```

Schema is created idempotently at application startup (`app/db.py`).

## Project structure

```
.
├── app/
│   ├── config.py           # Required environment settings (pydantic-settings)
│   ├── db.py               # PostgreSQL connection pool + schema DDL
│   ├── auth.py             # Session tokens, bearer dependency, constant-time admin check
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
│   ├── seed.py             # Demo students + applications
│   └── security_probe.py   # 27-check authorization/MIME/upload/login probe
├── loadtest/
│   └── locustfile.py       # Locust task mix used for all load tests
├── docs/
│   ├── REPORT.md           # Full project report
│   ├── REPORT.docx         # Word version of the report
│   └── checklist.md        # Final submission/demo checklist
├── screenshots/            # Evidence, indexed in screenshots/NAMING_MAP.md
├── Dockerfile              # Multi-stage build, runs as non-root UID 10001
├── LICENSE                 # MIT
├── .dockerignore
├── requirements.txt        # Pinned dependencies (UTF-8, pip freeze)
├── .env.example            # Required keys, placeholder values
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
#    Copy .env.example to .env and fill in every key. All values are required;
#    the app refuses to start rather than falling back to a built-in default.
#    The values below are for this local, disposable lab only:
#    DATABASE_URL=postgresql://postgres:devpass@localhost:5432/portal
#    MINIO_ENDPOINT=localhost:9000
#    MINIO_ACCESS_KEY=devadmin
#    MINIO_SECRET_KEY=devpass123
#    MINIO_BUCKET=documents
#    ADMIN_TOKEN=replace-with-a-long-random-value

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
  --from-literal=ADMIN_TOKEN=replace-with-a-long-random-value

#    The devpass/devpass123 values are disposable local-lab credentials.
#    Replace them (and ADMIN_TOKEN) before using this anywhere else.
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
kubectl create configmap locustfile --from-file=locustfile.py=loadtest/locustfile.py
kubectl create deployment locust --image=locustio/locust:latest
# mount the ConfigMap at /mnt/locust and run:
#   locust -f /mnt/locust/locustfile.py --host http://student-portal
kubectl port-forward deploy/locust 8089:8089
# open http://localhost:8089, host = http://student-portal
```

The Locust file signs each virtual user in once (`POST /login`) and sends the
resulting bearer token on the protected tasks, so the measured traffic matches
what the application actually accepts.

Measured results (task mix: `/health` 5, `/applications` 3, `/instance` 2, `/status/1` 1):

| Users | RPS | Requests | Failures | Median | p95 | p99 |
|---|---|---|---|---|---|---|
| 25 | 12.4 | 1,398 | 1 (0.07 %) | 5 ms | 9 ms | 31 ms |
| 50 | 24.6 | 5,384 | 0 | 7 ms | 19 ms | 45 ms |
| 100 | 48.9 | 10,084 | 0 | 7 ms | 20 ms | 120 ms |
| 200 | 99.1 | 16,515 | 0 | 7 ms | 52 ms | 190 ms |

200 users is the maximum stable load actually tested; no higher figure is claimed.
These four runs were taken on Day 19–20, **before** session authentication was
added, when the task mix used the then-public endpoints. After access control
landed, the same authenticated mix was re-run at 100 users for 150 s:

| Users | RPS | Requests | Failures | Median | p95 | p99 |
|---|---|---|---|---|---|---|
| 100 (authenticated) | 41.1 | 6,161 | 0 | 12 ms | 320 ms | 1.9 s |

That run expanded from 2 to 5 replicas through the HPA and finished with zero
restarts. `POST /login` is the expensive call (bcrypt cost 12): p50 2.5 s while
the 100 users ramped in over 50 s, but no failures. An earlier attempt that
spawned 100 users in 20 s saturated both 500m CPU limits and a 1 s liveness
timeout restarted healthy pods; the probes now use a 5 s timeout plus a startup
probe. The full discussion is in [`docs/REPORT.md`](docs/REPORT.md), and the
submission checklist is in [`docs/checklist.md`](docs/checklist.md).


## Security measures

Authentication and authorization:

- `POST /register` and `POST /login` return an opaque **session bearer token**
  (`secrets.token_urlsafe(32)`). Only its SHA-256 digest is stored, in the
  `sessions` table, with a 12-hour expiry.
- Every data endpoint requires `Authorization: Bearer <token>` and resolves the
  caller from that token. A body/query `student_id` is never trusted; a
  mismatched id returns `403`.
- Applications and documents are filtered by owner. Another student's id returns
  `404` for status, download and presigned-URL requests, so ids cannot be probed.
- `POST /logout` deletes the server-side session, so a copied token stops working.
- Passwords are stored only as **bcrypt** hashes (`$2b$12$...`); login returns the
  same error for an unknown email and a wrong password, and hashes the password
  against a dummy hash when the account does not exist, so response time does not
  reveal which emails are registered.
- Emails are compared lowercase; `init_db()` normalises any pre-existing
  mixed-case rows with `UPDATE students SET email = lower(email)` at startup.
- Admin statistics require `X-Admin-Token`, compared with `hmac.compare_digest`.
- Uploads are classified from the file bytes (`%PDF-`, PNG signature, JPEG
  `FF D8 FF`), not the browser-supplied MIME type. Unknown bytes are rejected
  with `415`; a declared type that contradicts the bytes is rejected with `400`.
  Only `MAX_SIZE + 1` bytes are read, so an oversized upload is rejected with
  `413` without being loaded into memory.
- Credentials are **required at startup** (no fallback defaults): a missing
  environment variable stops the app instead of silently using a dev value.
  `.env.example` lists every required key; `.env` is git-ignored and untracked.
- The container runs as UID 10001 (non-root).
- Responses set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and
  `Referrer-Policy: no-referrer`.
- Kubernetes credentials come from `ConfigMap`/`Secret` objects — no secret
  material in manifests or git.

`docs/security-probe.txt` records the 27-check authorization probe against the
deployed build (anonymous `401`, cross-student `403`/`404`, forged `student_id`
`403`, MIME spoofing `400`/`415`, oversized upload `413`, mixed-case login,
token revocation `401`). `docs/login-timing.txt` records the measured login
latency for an unknown email versus a wrong password: the medians agree within
10 % because both paths run bcrypt.

Known limitations, stated rather than hidden:

- Traffic inside the cluster is plain HTTP; TLS termination is out of scope.
- The browser keeps the bearer token in `localStorage`, which relies on there
  being no XSS. An `HttpOnly` cookie with CSRF protection would be stronger.
- A presigned URL is time-limited but grants access to anyone who holds it.
- `/login` has no rate limiting; bcrypt cost slows guessing but does not stop a
  request flood.
- `POST /register` answers `409` for an email that is already taken, so
  registration can be used to test whether an address has an account. Login
  itself is kept timing-neutral; registration is not.
- There is no password reset or multi-factor authentication.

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
