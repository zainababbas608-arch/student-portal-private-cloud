# Student Services Portal on a Private Cloud

**Course:** Cloud Computing — Open-Ended Lab
**Project:** Design and deployment of a three-tier student services application on a private Kubernetes cluster
**Prepared by:** Zainab Abbas
**Repository:** <https://github.com/zainababbas608-arch/student-portal-private-cloud>
**Date:** December 2026

---

## Abstract

This report documents the design, implementation and evaluation of a small private cloud that hosts a Student Services Portal. The portal is a FastAPI application backed by PostgreSQL for structured records and MinIO for document storage, packaged as a Docker image and deployed on a single-node Kubernetes cluster created with Minikube. The work covers the full lifecycle required by the lab: environment verification, application development, containerisation, Kubernetes deployment with health probes and resource limits, persistent storage, backup and restore, manual and automatic scaling, monitoring with Prometheus and Grafana, load testing with Locust, and six fault-tolerance experiments.

All figures in this report were measured on the running system. Load tests reached a stable 200 concurrent Locust users producing about 99 requests per second with a median response time of 7 ms and a 95th percentile of 52 ms, without errors during the measured window; those runs predate session authentication, and Section 4.8 reports a separate authenticated run at 100 users (41.1 requests per second, zero failures). The fault-tolerance experiments showed that Kubernetes replaced a deleted application pod without dropping requests through the Service, restarted an unhealthy container through its liveness probe, and preserved all database records across a database pod restart because the data lives on a PersistentVolumeClaim. The main limitation identified is that CPU requests, not CPU limits, become the binding constraint under load, which is expected on a single-node cluster with two application replicas.

---

## 1. Introduction

### 1.1 Aim

Build and operate a complete three-tier private cloud on free and open-source software, and demonstrate that it satisfies the practical requirements of the course: reproducibility, persistence, scalability, observability and fault tolerance.

### 1.2 Objectives

1. Verify that the workstation meets the lab's hardware and software requirements.
2. Develop a containerised student services API with authentication, file storage and a protected admin endpoint.
3. Deploy the application on Kubernetes with multiple replicas, health probes, resource requests/limits and configuration injected from ConfigMaps and Secrets.
4. Prove data persistence and disaster recovery with PostgreSQL, MinIO and a tested backup/restore procedure.
5. Demonstrate load balancing, manual scaling and Horizontal Pod Autoscaling (HPA).
6. Monitor the cluster with Prometheus and Grafana and identify the bottleneck under load.
7. Measure capacity with Locust and report only the load that was actually achieved.
8. Inject six realistic failures and verify automatic recovery.

### 1.3 Scope and limitations

The cluster is a single Minikube node running on a laptop. This is sufficient to demonstrate every Kubernetes concept in the lab, but it is not a highly available cluster: there is no second physical node, so node-level failure is out of scope. The Minikube Docker driver does not expose NodePorts reliably on this machine, so Service-level tests were performed from inside the cluster (from the Locust pod) or through `kubectl port-forward`. Where a screenshot contains development credentials, this is noted as a hygiene defect rather than presented as good practice.

---

## 2. System Design

### 2.1 Architecture

![Architecture diagram](../screenshots/phase12/phase12_architecture-diagram.png)

*Figure 1 — Three-tier architecture: a Locust/client entry point, the `student-portal` Service, two FastAPI replicas, PostgreSQL and MinIO with persistent volumes, and the Prometheus/Grafana monitoring stack.*

The system has three tiers:

| Tier | Component | Kubernetes object | Purpose |
|---|---|---|---|
| Presentation / client | Locust, browser, `curl` | — | Generates traffic and demonstrates the API |
| Application | `student-portal` (FastAPI + Uvicorn) | Deployment, 2 replicas | REST API, business logic, password hashing, presigned URLs |
| Data | PostgreSQL 16 | StatefulSet + headless Service + PVC (1 GiB) | Students, applications, document metadata |
| Data | MinIO | Deployment + PVC (1 GiB) + ClusterIP Service | Document objects, S3-compatible API |
| Platform | Prometheus, Grafana, kube-state-metrics, node-exporter | kube-prometheus-stack Helm release | Metrics collection, dashboards, alerting |
| Scaling | HPA | HorizontalPodAutoscaler | 2–5 replicas at 60 % CPU target |

### 2.2 Request flow

1. A client sends `GET /health` or `GET /applications` to the `student-portal` Service.
2. The Service (ClusterIP/NodePort, session affinity `None`) selects a ready pod from its endpoint list and forwards the request.
3. The FastAPI pod queries PostgreSQL through `psycopg` for structured data.
4. For document upload or download, the pod talks to the MinIO Service, either stores an object or streams it back through the API, and can also return a time-limited presigned URL to the authenticated owner.
5. Prometheus scrapes kubelet, node-exporter, kube-state-metrics and the Kubernetes API; Grafana visualises the metrics.

### 2.3 Design decisions

| Decision | Reason |
|---|---|
| FastAPI + Uvicorn | Small, typed, auto-generated OpenAPI documentation at `/docs`; fast enough that the lab focuses on the cloud layer |
| PostgreSQL as a StatefulSet | Stable network identity (`postgres-0`) and a volumeClaimTemplate give durable storage |
| MinIO instead of host directories | Exercises object storage and presigned URLs, mirroring real cloud storage |
| 2 application replicas | Demonstrates Service load balancing and allows one pod to fail without downtime |
| Probes on `/health` | The same endpoint powers readiness (do not route to a starting pod) and liveness (restart a stuck container) |
| Requests 100m/128Mi, limits 500m/512Mi | Guarantees a CPU share for scheduling while capping burst usage; makes the HPA target meaningful |
| ConfigMap + Secret | No configuration or credentials in the image or in git |
| kube-prometheus-stack | One Helm release provides Prometheus, Grafana, node-exporter and kube-state-metrics |

---

## 3. Implementation

### 3.1 Application

The application also serves a student-facing web interface at `/`, built as a
server-rendered Jinja page (`app/templates/index.html`) with plain CSS and vanilla
JavaScript (`app/static/`). It uses the same JSON endpoints documented below, so there
is no second backend or build pipeline to operate. The interface supports registration,
sign-in, application submission, status viewing, document upload and document opening.

![Student portal web interface](portal-ui.png)

*Figure 2 — The student interface served by the FastAPI application (signed-in state).*

The API exposes the following endpoints:

| Method | Path | Behaviour | Access |
|---|---|---|---|
| GET | `/` | Student-facing web interface (Jinja + vanilla JavaScript) | public |
| GET | `/api` | Service metadata and links | public |
| GET | `/health` | Returns `{"status":"healthy"}`; used by both probes | public |
| GET | `/instance` | Returns the container hostname; used to prove load balancing | public |
| POST | `/register` | Creates a student (bcrypt cost 12) and returns a session token | public |
| POST | `/login` | Verifies credentials; identical error for unknown email and wrong password | public |
| GET | `/me` | Returns the student resolved from the token | bearer |
| POST | `/logout` | Deletes the session server-side | bearer |
| POST | `/applications` | Creates an application owned by the token holder | bearer |
| GET | `/applications` | Lists only the token holder's applications | bearer |
| POST | `/documents` | Sniffs the bytes as PDF/PNG/JPEG (≤ 5 MB) and uploads to MinIO | bearer + owner |
| GET | `/documents/{id}/url` | Returns a presigned URL valid for one hour | bearer + owner |
| GET | `/documents/{id}/download` | Streams the document through the portal (MinIO stays private) | bearer + owner |
| GET | `/status/{id}` | Returns application status and attached documents | bearer + owner |
| GET | `/admin/stats` | Aggregate counts | `X-Admin-Token` |

The caller's identity comes from the bearer token, never from the request body
or query string. A `student_id` that does not match the token returns `403`;
another student's application or document returns `404`, so sequential ids
cannot be used to discover data.

The database schema is created idempotently at startup:

```sql
students      (id, name, email UNIQUE, password_hash, created_at)
applications  (id, student_id → students.id, full_name, program, status, created_at)
documents     (id, application_id → applications.id, object_key, uploaded_at)
sessions      (token_hash PK, student_id → students.id, created_at, expires_at)
```

### 3.2 Authentication and access control

Login alone is not authorization, so the final build issues a session token and
checks it on every data endpoint.

- `POST /register` and `POST /login` return `secrets.token_urlsafe(32)`. Only the
  SHA-256 digest is stored in `sessions`, together with the student id and a
  12-hour expiry; a database dump therefore does not contain usable tokens.
- A FastAPI dependency resolves the caller from `Authorization: Bearer <token>`
  and rejects missing, malformed or expired tokens with `401`.
- Ownership is enforced in SQL, not in the client: `WHERE student_id = %s` for
  applications and a join through `applications` for documents. A mismatched
  `student_id` in a body or query is rejected with `403`; another student's
  record returns `404` so ids cannot be enumerated.
- `POST /logout` deletes the session row, so a copied token stops working.
- The admin header is compared with `hmac.compare_digest` instead of `!=`.
- Passwords remain bcrypt cost-12 hashes (`$2b$12$…`); login returns the same
  error for an unknown email and a wrong password, and when the email is unknown
  it still runs `bcrypt.checkpw` against a dummy hash, so response time does not
  disclose which accounts exist. Emails are stored lowercase; `init_db()`
  normalises any pre-existing mixed-case rows at startup.
- Uploads are classified from their bytes (`%PDF-`, `\x89PNG\r\n\x1a\n`,
  `\xff\xd8\xff`), not from the browser-supplied MIME type. Only 5 MB + 1 byte is
  read, so an oversized file is rejected with `413` before it is held in memory.
  Unknown bytes return `415`; a declared type that contradicts the bytes returns
  `400`.
- Configuration has no fallback credentials: every value is required, and a
  missing environment variable prevents startup. `.env.example` documents the
  keys and `.env` remains git-ignored and untracked.
- The runtime image switches to UID 10001 (`appuser`), and responses set
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and
  `Referrer-Policy: no-referrer`.

The ownership rules were exercised against the deployed build by a 27-check
probe covering anonymous access, cross-student reads and writes, MIME spoofing,
oversized uploads, mixed-case login, the admin token and logout revocation; all
27 checks passed (`docs/security-probe.txt`).

**Limitations.** Traffic inside the cluster is plain HTTP; TLS termination is out
of scope for this lab. The browser stores the bearer token in `localStorage`, so
the design depends on the absence of XSS — an `HttpOnly` cookie with CSRF
protection would be stronger. Presigned URLs are time-limited but bearer-style,
`/login` has no rate limiting, and there is no password reset or MFA.
Registration returns `409` for an email that is already taken, so it can be used
to test whether an address has an account even though login is kept
timing-neutral. These are stated as residual risks, not claimed as solved.

### 3.3 Containerisation

A multi-stage Dockerfile builds dependencies in a builder stage and copies only the installed packages and application code into the runtime stage. The resulting `student-portal:1.0` image is 269 MB on disk. The image is loaded into Minikube with `minikube image load`, so the cluster does not need a registry.

### 3.4 Kubernetes deployment

Deployed objects:

| Object | Kind | Key settings |
|---|---|---|
| `student-portal` | Deployment | 2 replicas, RollingUpdate, startup/readiness/liveness on `/health` (5 s liveness timeout), 100m/128Mi requests, 500m/512Mi limits |
| `student-portal` | Service | NodePort 80 → 30080, session affinity `None` |
| `postgres` | StatefulSet + headless Service | 1 replica, `data-postgres-0` PVC 1 GiB, `pg_isready` readiness probe |
| `minio` | Deployment + PVC + Service | 1 GiB PVC, `/minio/health/ready` probe, `Recreate` strategy |
| `portal-config` | ConfigMap | `MINIO_ENDPOINT`, `MINIO_BUCKET`, `PORT` |
| `portal-secrets` | Secret | `DATABASE_URL`, MinIO keys, `ADMIN_TOKEN` |
| `student-portal` | HPA | min 2, max 5, 60 % CPU target |

The rollout order is data tier first, then the application, so that the first application pod can connect immediately.

---

## 4. Experiments and Results

### 4.1 Environment verification

The workstation is an Intel Core i7-1355U (10 cores, 12 logical processors) with 16 GB RAM, 96.2 GB free on C:, 122 GB free on D:, and Windows 11 Pro 64-bit. Git 2.55.0, VS Code 1.146.0, Docker 29.9.2 and Minikube v1.37.0 (Kubernetes server v1.37.0) were verified. `kubectl get nodes` reports the control-plane node `Ready`.

**Evidence:** `phase01_machine-specs.png`, `phase02_tools-verify.png`, `phase02_docker-hello-world.png`, `phase02_cluster-info-nodes-ready.png`.

### 4.2 Persistence, backup and restore

The PostgreSQL pod was deleted twice. Each time the StatefulSet recreated `postgres-0`, the PVC remained `Bound`, and the row count stayed at 1. A logical backup was then taken with `pg_dump` (6443 bytes). The dump was restored into a fresh database `portal_verify`; the restored counts were 1 student, 1 application and 1 document, and the record content matched the original. The original `portal` database was untouched. A document stored in MinIO remained downloadable through a presigned URL after the restarts.

**Evidence:** `phase06_records-saved.png`, `phase06_db-restart.png`, `phase06_data-survives.png`, `phase06_backup-restore.png`, `phase06_doc-survives-restart.png`.

### 4.3 Experiment A — load balancing across replicas

Thirty requests to `/instance` were sent through the Service for each replica count:

| Replicas | Distribution of 30 requests | Observation |
|---|---|---|
| 1 | 30 / 0 / 0 | All requests reached the single pod |
| 2 | 18 / 12 | Roughly even, random per connection |
| 3 | 15 / 11 / 4 | All three pods served traffic |

The Service uses session affinity `None`, so distribution is random per connection rather than strictly round-robin; with 30 samples the split is approximately even. Endpoints were verified after each scaling step.

**Evidence:** `phase07_scaled-replicas.png`, `phase07_replica-ids.png`.

### 4.4 Experiment B — Horizontal Pod Autoscaling

The metrics-server addon was enabled and an HPA was created with a 60 % CPU target, minimum 2 and maximum 5 replicas. Under a CPU stress load the HPA observed 205 % of the target and scaled the Deployment from 2 → 4 → 5 replicas. `kubectl describe hpa` reported `AbleToScale=True`, `ScalingActive=True` and `ScalingLimited=False` (within range). After the load stopped, the HPA scaled back down to 2 replicas.

**Evidence:** `phase08_hpa-created.png`, `phase08_hpa-describe.png`, `phase08_replica-change.png`.

### 4.5 Monitoring with Prometheus and Grafana

Prometheus targets for Grafana, the API server, CoreDNS, kubelet and node-exporter were `UP`. Grafana used the in-cluster Prometheus data source as its default and passed the datasource test. Two dashboards were used: the stock *Kubernetes / Compute Resources / Namespace (Pods)* dashboard and a custom *Student Portal — Cluster Overview* dashboard with pod count, replica count, CPU, memory and request-rate panels plus time series.

| Observation | Value |
|---|---|
| Application pod memory (steady) | ≈ 54.5 MiB each (128 MiB request, 512 MiB limit) |
| CPU during stress, as % of requests | 92.5 % |
| CPU during stress, as % of limits | 18.5 % |
| Peak CPU, as % of requests | 97.1 % |
| Peak CPU, as % of limits | 19.4 % |
| Memory during stress, as % of requests | 65.6 % |

The gap between "percent of requests" and "percent of limits" is the key finding: two replicas exhaust their guaranteed CPU share long before they approach their hard limits. The application has no `/metrics` endpoint, so the request-rate panel is honestly labelled as a proxy derived from container network receive packets per second, not as application-level request counts.

**Evidence:** `phase09_prometheus-targets.png`, `phase09_grafana-datasource.png`, `phase09_dashboard-idle.png`, `phase09_dashboard-cpu-usage.png`, `phase09_dashboard-memory-usage.png`, `phase09_dashboard-load.png`, `phase09_bottleneck.png`.

### 4.6 Experiment C — load testing with Locust

Locust ran inside the cluster and targeted `http://student-portal`, so traffic passed through the Service and both replicas. The task mix was `/health` weight 5, `/applications` weight 3, `/instance` weight 2 and `/status/1` weight 1. Each run was allowed to reach a steady state before the statistics were captured.

**Timing note.** The four runs below were taken on Day 19–20, before session
authentication existed, when `/applications` and `/status` were public. They are
kept as the historical capacity baseline. Section 4.8 reports a re-run of the
same mix against the authenticated build.

| Run | Users | Duration | Requests | Failures | RPS at capture | Median | 95th pct | 99th pct | Average | Max |
|---|---|---|---|---|---|---|---|---|---|---|
| Baseline | 25 | ~2 min | 1,398 | 1 (0.07 %) | 12.4 | 5 ms | 9 ms | 31 ms | 7.34 ms | — |
| Normal | 50 | ~3 min | 5,384 | 0 | 24.6 | 7 ms | 19 ms | 45 ms | 9.38 ms | 135 ms |
| Medium | 100 | ~3 min | 10,084 | 0 | 48.9 | 7 ms | 20 ms | 120 ms | 10.93 ms | 517 ms |
| Max stable tested | 200 | ~3 min | 16,515 | 0 | 99.1 | 7 ms | 52 ms | 190 ms | 14.48 ms | 496 ms |

Observations:

- Throughput scales almost linearly with users: 25 → 12.4 RPS, 50 → 24.6, 100 → 48.9, 200 → 99.1. Each additional 25 users adds roughly 12 RPS.
- Median latency stays flat at 6–7 ms up to 200 users. Tail latency grows (p95 9 → 19 → 20 → 52 ms; p99 31 → 45 → 120 → 190 ms), which is the expected queueing effect as the two pods approach their CPU requests.
- The single failure in the baseline was a first-request outlier during ramp-up, not a sustained error; the three larger runs completed the measured window with zero failures.
- 200 users is the maximum stable load actually tested and achieved. No 500-user figure is claimed, because it was not measured.

**Evidence:** `phase10_locust-baseline.png`, `phase10_locust-baseline-rps.png`, `phase10_locust-baseline-response-times.png`, `phase10_locust-normal.png`, `phase10_locust-normal-charts.png`, `phase10_locust-medium.png`, `phase10_locust-medium-charts.png`, `phase10_locust-max-stable.png`, `phase10_locust-max-stable-charts.png`.

### 4.7 Fault-tolerance experiments

Six failures were injected deliberately, and the recovery was observed rather than assumed.

| # | Experiment | Injection | Observed result |
|---|---|---|---|
| 1 | Pod deletion | `kubectl delete pod` on one of two application pods | Deployment created a replacement; both replicas ready again; `kubectl exec` health check through the Service returned `{"status":"healthy"}` |
| 2 | Service continuity | 16 requests through the Service, deleting one pod after request 8 | 16/16 HTTP 200; requests 9–11 went to the surviving pod and later requests reached the replacement (`h2ng2`) |
| 3 | Liveness restart | Patched the liveness probe path to a 404 path | Kubelet marked the container unhealthy and restarted it (`RESTARTS` 1); manifest re-applied and rollout completed |
| 4 | Database restart | `kubectl delete pod postgres-0` | StatefulSet recreated the pod; PVC stayed `Bound`; the application row count was still 1 and the record was intact |
| 5 | Scale-down | 3 → 2 replicas while sending requests | 6/6 requests succeeded at 3 replicas and 6/6 after scale-down; endpoints list shrank to the two remaining pods |
| 6 | Restore verification | Restored `backup.sql` into a fresh `portal_verify` database | 1 student, 1 application, 1 document restored; record `1 | Cluster Test | BSc IT | Submitted` matched the source; original database still intact |

Experiment 3 deserves a note: freezing PID 1 with `SIGSTOP` was attempted first, but the container image does not include `kill`/`ps`, and the runtime's PID namespace did not propagate the signal as expected. The experiment was therefore performed by pointing the liveness probe at a path that returns 404. This still tests the real mechanism — the kubelet's probe failure and container restart — and the report states the method honestly.

**Evidence:** `phase11_pod-deleted.png`, `phase11_service-continues.png`, `phase11_liveness-restart.png`, `phase11_db-restart-recovery.png`, `phase11_scale-down.png`, `phase11_restore-verified.png`.

### 4.8 Experiment D — access control and authenticated load

The authorization rules were exercised on the deployed image with a 27-check
probe (`docs/security-probe.txt`), not inferred from the source. It creates two
independent students and confirms that:

- anonymous requests to `/applications`, `/status/{id}`, `/me` and document
  download return `401`;
- student B's application list contains none of A's rows;
- B filtering by A's `student_id` returns `403`, while A's status, download and
  presigned URL return `404` to B;
- B submitting an application as A, or uploading to A's application, returns
  `403`/`404`;
- HTML bytes declared as `image/png` return `415`, PNG bytes declared as
  `application/pdf` return `400`, and PNG bytes declared as
  `application/octet-stream` are accepted as PNG;
- a 5 MB + 1 byte upload returns `413`;
- an account registered as `Probe.Mixed.…@Example.COM` can sign in with the
  lowercase address;
- an absent or wrong admin token returns `401`, the correct token returns `200`;
- logout makes A's token return `401` while B's token still works.

All 27 checks passed. Separately, ten interleaved logins with an unknown email
and ten with a known email plus a wrong password gave medians of 1.25 s and
1.20 s (ratio 1.04); the earlier build answered unknown emails almost instantly
because it skipped bcrypt. The measurement is in `docs/login-timing.txt`.

The legacy-email migration was also exercised end to end: a row inserted
directly into PostgreSQL as `Legacy.Case.Probe@Example.COM` was lowercased by
`init_db()` when the replacement pod started, and then logged in with the
lowercase address.

The authenticated task mix was then re-run at 100 users for 150 s with a 2
users/s ramp: **41.1 RPS, 6,161 requests, 0 failures, p50 12 ms, p95 320 ms,
p99 1.9 s**. The HPA expanded the Deployment from 2 to 5 replicas during the
run. Login is the expensive operation: bcrypt cost 12 gave p50 2.5 s while 100
users logged in over 50 s, with no failures.

The first attempt used a 5 users/s ramp (100 users in 20 s). Both pods saturated
their 500m CPU limits, `/health` took longer than the 1 s liveness timeout, and
the kubelet restarted both healthy pods: 407 of 2,510 requests failed (16.2 %)
with `connection refused` errors. This was a real configuration defect, not a
load-test artefact. The probes were changed to a startup probe plus 3 s
readiness and 5 s liveness timeouts, and the re-run above completed with zero
restarts and zero failures. The lesson is that a probe timeout must exceed the
worst-case handler latency under CPU throttling, and bcrypt verification is that
worst case.

**Evidence:** `docs/security-probe.txt`; the authenticated Locust statistics were
captured from the running Locust web UI.

---

## 5. Discussion

### 5.1 What worked well

- **Declarative deployment.** The whole environment can be recreated from four manifests plus one Helm release; no manual cluster state is required beyond Secrets.
- **Health probes.** The same `/health` endpoint supports both readiness (traffic only to ready pods) and liveness (automatic restart of a stuck container). Experiment 3 shows the liveness path works end to end.
- **Stateless application tier.** Session records live in PostgreSQL rather than in process memory, and documents live in MinIO, so any replica can serve any request. This is what makes pod deletion and scale-down invisible to clients.
- **Persistent data tier.** The PVC is the reason the database survived pod deletion; the backup/restore test proves the dump is usable, not merely produced.
- **Observability.** Prometheus and Grafana made the bottleneck visible: CPU requests saturate at ~97 % while limits remain below 20 %.

### 5.2 Bottlenecks and limits

The application pods are CPU-bound under load. With 100m CPU requested per pod and two pods, the namespace has 200m of guaranteed CPU; the stress run consumed essentially all of it. Latency tails grow sharply beyond 100 users while median latency stays low, which is the signature of queueing at the CPU request boundary rather than a memory or I/O limit. Raising the CPU request, adding replicas, or enabling the HPA would each move this boundary; the HPA experiment already demonstrated the replica path.

Authentication adds two costs. Each protected request performs one indexed
session lookup, which raised median latency from 7 ms to 12 ms. Login performs a
bcrypt cost-12 verification, the most expensive handler in the application: 100
logins spread over 50 s had a 2.5 s median and dominated CPU during the ramp. A
production system would rate-limit `/login`, consider an external identity
provider, and size the CPU limit for the verification cost rather than the read
path. The probe-timeout bug in Section 4.8 is the same finding seen from the
kubelet's side.

The single-node cluster also means that "high availability" here is pod-level, not node-level. A node failure would take down every pod, including the database. A production design would use a multi-node cluster, a replicated database (or a managed database service), and object storage replicated across failure domains.

### 5.3 Evidence quality and hygiene

All screenshots were captured from the running system during this project. Two early screenshots (`phase05_docker-run.png`, `phase05_minio-bucket.png`) contain development credentials in the command line. They are retained because they document real commands, but the credentials are local development values and the report does not present them as a pattern to copy. The security sweep screenshot confirms that `.env` is ignored by git and has never been tracked.

The final repository also carries an MIT `LICENSE`, a UTF-8 `requirements.txt`
(the original PowerShell redirect produced UTF-16, which GitHub and many tools
render badly), a `.env.example` with placeholder values, and a repository
description and topics. Development fallbacks for the database URL, MinIO keys
and admin token were removed from `app/config.py`; configuration now fails fast
instead of silently running with known credentials. `argon2-cffi`,
`pycryptodome` and `opentelemetry-api` remain in the pinned file because they are
transitive dependencies of `minio` and `fastapi`, not because the application
imports them directly.

---

## 6. Challenges and Lessons Learned

| Challenge | Resolution | Lesson |
|---|---|---|
| Minikube Docker driver did not expose NodePort 30080 to the host | Used `kubectl port-forward` and in-cluster requests from the Locust pod | Test the actual path clients use; do not assume a NodePort is reachable from the host |
| No `/metrics` endpoint in the application | Used container network receive packets per second as a clearly labelled proxy | Application-level metrics need to be designed in, not retrofitted |
| `SIGSTOP` on PID 1 did not trigger a restart | Switched to a failing liveness probe path to exercise the same kubelet mechanism | Test the mechanism, and document the method honestly |
| PowerShell 5.1 does not parse some JSON patch quoting | Used `--patch-file` with a JSON file | Keep complex patches in files, not inline strings |
| HPA scaled to 5 replicas and stayed there briefly after load stopped | Waited for the scale-down stabilization window / removed the HPA for the idle capture | Autoscalers have hysteresis by design; plan around it when capturing evidence |
| Image pull behaviour with a locally built image | `minikube image load` and `imagePullPolicy: IfNotPresent` | Local clusters need an explicit image-loading step |
| Early API trusted a client-supplied `student_id` and returned every application | Added opaque session tokens and SQL ownership checks, then proved the rules with a 27-check probe | A login endpoint that returns an id protects nothing; authorization must be enforced on every request |
| A 1 s liveness timeout restarted healthy pods during a login burst | Added a startup probe and raised readiness/liveness timeouts to 3 s/5 s | Probe timeouts must exceed worst-case handler latency under CPU throttling |
| Docker reused a cached `COPY app` layer, deploying a stale image | Rebuilt with `--no-cache` and verified the file inside the image before rollout | Verify the artefact, not just the build exit code |
| Login skipped bcrypt for unknown emails, leaking account existence by response time | Always verify against a dummy bcrypt hash when no row matches | An identical error message is not enough; the timing must be identical too |
| `file.file.read()` buffered the whole upload before the 5 MB check | Read `MAX_SIZE + 1` bytes | Validate a limit without first allocating past it |
| Login lowercased the email while old rows kept capitals | Normalised emails at startup with an idempotent `UPDATE` | A lookup rule change is a data migration, not just a code change |

---

## 7. Conclusion

The project delivered a working private cloud for a student services portal, not just a set of manifests. The application runs with two replicas behind a Kubernetes Service, stores structured data in PostgreSQL on a PersistentVolumeClaim, stores documents in MinIO, and is monitored by Prometheus and Grafana. Access is controlled by server-side session tokens with per-record ownership checks, verified by 25 passing probes. Load testing reached a measured 200 concurrent users (pre-auth build) and 41.1 requests per second for the authenticated mix at 100 users, and the fault-tolerance experiments showed automatic recovery from pod deletion, an unhealthy container, database pod restart and scale-down.

The most important engineering result is the identification of CPU requests as the binding constraint. That finding explains the latency curve and points directly at the next improvement: more replicas, a larger CPU request, or both. The project also demonstrated that persistence and backup/restore must be tested, not assumed: deleting the database pod was harmless only because the data was on a PVC, and the dump was trustworthy only after it was restored into a separate database and compared.

## 8. Future Work

1. Move to a multi-node cluster and spread replicas across nodes with pod anti-affinity.
2. Replace the single PostgreSQL StatefulSet with a replicated setup (e.g., CloudNativePG) and test failover.
3. Add application-level Prometheus metrics (`/metrics`) and alerting rules for error rate and p95 latency.
4. Add an Ingress controller with TLS instead of NodePort/port-forward.
5. Replace the `localStorage` bearer token with an `HttpOnly`, `SameSite` cookie plus CSRF protection, and add rate limiting to `/login`.
6. Add CI to build and scan the image, run the authorization probe, and a GitOps controller to reconcile the manifests.
7. Automate the load and fault experiments as a repeatable test suite.

---

## Appendix A — Evidence index

Every screenshot is listed with its content and status in [`screenshots/NAMING_MAP.md`](../screenshots/NAMING_MAP.md). The report refers to the files by name; the naming convention is `phase##_descriptive-name.png` inside `screenshots/phase##/`.

Text evidence: [`security-probe.txt`](security-probe.txt) records the 27 authorization, upload, login and revocation checks against the deployed build, [`login-timing.txt`](login-timing.txt) records the login-timing measurement, and [`checklist.md`](checklist.md) lists the commands and expected values for the demonstration.

## Appendix B — Reproduction summary

```powershell
# Build and load the image
docker build -t student-portal:1.0 .
minikube image load student-portal:1.0

# Data tier first
kubectl apply -f k8s/postgres.yaml
kubectl apply -f k8s/minio.yaml
kubectl rollout status statefulset/postgres --timeout=180s
kubectl rollout status deployment/minio --timeout=180s

# Application tier
kubectl apply -f k8s/app-deployment.yaml
kubectl apply -f k8s/app-service.yaml
kubectl rollout status deployment/student-portal --timeout=180s

# Autoscaling and monitoring
kubectl autoscale deployment student-portal --cpu-percent=60 --min=2 --max=5
helm install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace

# Reach the API
kubectl port-forward svc/student-portal 8080:80
```

## Appendix C — Viva preparation (short answers)

- **Why two replicas?** To demonstrate Service load balancing and to survive the loss of one pod; the second replica also gives the HPA a meaningful minimum.
- **Why a StatefulSet for PostgreSQL?** Stable identity and stable storage per replica; the volumeClaimTemplate binds a PVC that outlives the pod.
- **What happens when a pod dies?** The ReplicaSet notices the missing replica, creates a new pod, and the readiness probe keeps it out of the Service until it is ready.
- **How do you know the backup works?** It was restored into a separate database and the row counts and record contents were compared with the source.
- **What is the bottleneck?** CPU requests: the pods reach ~97 % of their requested CPU while staying below 20 % of their limits, so latency tails grow once the guaranteed CPU is exhausted.
- **Is this highly available?** At the pod level, yes; at the node level, no, because the cluster has a single node.
- **How does authorization work?** Login returns a random bearer token; only its SHA-256 digest is stored in `sessions` with a 12-hour expiry. Every data endpoint resolves the caller from that token and filters rows by owner, so a client-supplied `student_id` is ignored or rejected.
- **What happens if I request another student's document?** The ownership join returns no row and the API responds `404`, so ids cannot be probed. `docs/security-probe.txt` records the check.
- **Where do credentials come from?** Required environment variables sourced from Kubernetes Secrets (or a local, git-ignored `.env`); there are no fallback defaults in the code.
- **Is the token in `localStorage` ideal?** No; it depends on the absence of XSS. An `HttpOnly` cookie with CSRF protection is the stronger design and is listed as future work.
