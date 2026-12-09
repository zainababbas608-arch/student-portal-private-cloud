# Screenshot Naming Map — Cloud Computing Open-Ended Lab

Convention: `phase##_descriptive-name.png` — lowercase, hyphenated words, zero-padded phase numbers.
Each phase's screenshots live in `screenshots/phase##/`.
Phase numbers follow the solo project plan (4 weeks, Days 1–26); the plan day and lab-manual task are noted per section.

Evidence must come from your own implementation (lab manual §17: no copied screenshots).
Never show real passwords, access keys, or tokens in screenshots (§11).

---

## Phase 01 — Machine Specs (Day 1; manual §6)
| Filename | Content | Status |
|---|---|---|
| `phase01_machine-specs.png` | CPU model/cores, RAM total, free disk (C:/D:), OS caption in one terminal view | ✅ filed |

Recorded machine data: Intel i7-1355U, 10 cores / 12 logical, 16 GB RAM, C: 96.2 GB free, D: 122 GB free, Windows 11 Pro 64-bit — meets minimums.

## Phase 02 — Environment Verification (Days 1–2; manual Task 1)
| Filename | Content | Status |
|---|---|---|
| `phase02_tools-verify.png` | §1.2 Verify tools: git 2.55.0 · VS Code 1.146.0 · Docker 29.9.2 + `docker info` daemon check | ✅ filed |
| `phase02_docker-hello-world.png` | §1.4 Launch Docker Desktop: `wsl --status` (docker-desktop, WSL2), Docker version, `docker run --rm hello-world` success | ✅ filed |
| `phase02_cluster-info-nodes-ready.png` | `kubectl cluster-info` + `kubectl get nodes -o wide` — minikube Ready control-plane, v1.37.0, containerd 2.3.4, Debian 12 WSL2 | ✅ filed |

## Phase 03 — Kubernetes Basics Practice (Day 3; plan "Learn/refresh")
| Filename | Content | Status |
|---|---|---|
| `phase03_kubectl-pods-wide.png` | `kubectl get pods -o wide` — `demo` Deployment, 2 replicas Running (recreate-attempt error visible, harmless) | ✅ filed |
| `phase03_kubectl-services.png` | `kubectl get services` — `demo` ClusterIP exposed on 80/TCP alongside default `kubernetes` service | ✅ filed |

## Phase 04 — FastAPI Student Services App, local (Days 4–6; manual Task 2)
| Filename | Content | Status |
|---|---|---|
| `phase04_registration-request.png` | POST /register request body (Swagger) — test account payload | ✅ filed |
| `phase04_registration-response.png` | POST /register 201 response: id 1, name, email, "Registration successful" — password never returned | ✅ filed |
| `phase04_login-success.png` | POST /login 200 — student_id 1, "Login successful" | ✅ filed |
| `phase04_login-invalid.png` | POST /login 401 — "Invalid email or password" (same message as unknown email: no account enumeration) | ✅ filed |
| `phase04_health-instance.png` | `/health` → `{"status":"healthy"}` and `/instance` → hostname, both 200 | ✅ filed |
| `phase04_db-tables.png` | `\dt` in portal-db: students, applications, documents tables exist | ✅ filed |
| `phase04_password-hashed.png` | SQL check `password_hash = 'testpass123'` → `f` — proves plaintext is not stored | ✅ filed |
| `phase04_password-hash-prefix.png` | bcrypt proof: `left(password_hash,7)` = `$2b$12$` (cost factor 12), length 60 — confirms bcrypt, not plaintext | ✅ filed |
| `phase04_application-submit.png` | POST /applications 201 — `application_id: 3`, `status: "Submitted"`; row persisted in `applications` | ✅ filed |
| `phase04_minio-bucket.png` | `mc ls local` — `documents/` bucket exists in portal-minio | ✅ filed |
| `phase04_document-upload.png` | POST /documents 201 — `document_id: 2`, object_key `applications/1/3946dcc4…_phase01_machine-specs.png`, `size_bytes: 55334` | ✅ filed |
| `phase04_minio-objects.png` | `mc ls --recursive local/documents` — two 54 KiB objects under `applications/1/` (upload tested twice) | ✅ filed |
| `phase04_status-endpoint.png` | GET /status/1 — application_id, status "Submitted", program, submitted_at, documents list with object keys | ✅ filed |
| `phase04_admin-endpoint.png` | /admin/stats: 401 without token ("Invalid admin token"), 200 with X-Admin-Token — counts students 3 / applications 3 / documents 2 | ✅ filed |
| `phase04_document-download.png` | Presigned URL from `/documents/1/url` → localhost:9000 displays the uploaded PNG (proof storage is reachable) | ✅ filed |
| `phase04_local-services.png` | `docker ps` — `portal-db` (postgres:16, 5432) + `portal-minio` (bitnamilegacy/minio:2025.7.23-debian-12-r5, 9000–9001) Up alongside minikube | ✅ filed |

## Phase 05 — Dockerization + K8s Deployment, 2 replicas (Days 7–12; manual Tasks 3–4, Milestone M3)
| Filename | Content | Status |
|---|---|---|
| `phase05_docker-build.png` | Multi-stage Dockerfile build: `[+] Building 95.2s (12/12) FINISHED`, stages builder + runtime, image `student-portal:1.0` created (62.8 MB content) | ✅ filed |
| `phase05_docker-run.png` | `docker run -d --name portal-app -p 5001:5000` with env config → container up, Uvicorn on :5000, `/health` 200, `/applications` JSON. ⚠ dev credentials visible — consider re-capturing with masked values | ✅ filed |
| `phase05_manifests-applied.png` | Deployment `student-portal` applied and rolled out: `rollout restart` + `rollout status` showing 2/2 replicas updated, "successfully rolled out" | ✅ filed |
| `phase05_kubectl-apply-manifests.png` | `kubectl apply` of all four manifests: k8s/postgres.yaml (StatefulSet configured), minio.yaml (PVC + deployment + service), app-deployment.yaml, app-service.yaml → rollout status success. Note: filename typo `postsgres.yaml` visible | ✅ filed |
| `phase05_pods-wide.png` | `kubectl get pods -o wide` — minio, postgres-0, and 2× student-portal replicas Running on minikube with pod IPs | ✅ filed |
| `phase05_deployments-services.png` | `kubectl get deployments` (student-portal 2/2) + `kubectl get services` (student-portal NodePort 30080, minio, postgres) | ✅ filed |
| `phase05_describe-deployment.png` | Full `describe deployment student-portal`: replicas 2 desired/2 available, RollingUpdate strategy, image `student-portal:1.0` port 5000, requests 100m/128Mi + limits 500m/512Mi, liveness & readiness probes on /health, env from ConfigMap `portal-config` + Secret `portal-secrets`, rollout events | ✅ filed |
| `phase05_pg-statefulset-pvc.png` | `kubectl get statefulset` (postgres 1/1) + `kubectl get pvc` — data-postgres-0 and minio-data both **Bound**, 1Gi, RWO, standard class | ✅ filed |
| `phase05_minio-bucket.png` | In-cluster check: `kubectl exec deploy/student-portal -- python … bucket_exists('documents')` → `bucket: True`. ⚠ credentials `devadmin`/`devpass123` visible in command | ✅ filed |
| `phase05_replica-hits.png` | Service-level distribution proven: 10 in-cluster requests via `http://student-portal/instance` split evenly across both pods (`6hl29` ×5, `2d5r6` ×5). Endpoints confirmed 2/2, Session Affinity: None | ✅ filed |

## Phase 06 — Persistence & Backup/Restore (Days 13–14; manual Task 5)
| Filename | Content | Status |
|---|---|---|
| `phase06_records-saved.png` | COUNT(*) = 1 applications / 1 documents; SELECT id, full_name, status → "Cluster Test · Submitted" | ✅ filed |
| `phase06_db-restart.png` | `kubectl delete pod postgres-0` + `get pods -w`: replacement pod Running in 8s | ✅ filed |
| `phase06_data-survives.png` | Two delete/restart cycles: new pod ContainerCreating → Running each time, COUNT(*) still 1; PVCs remain Bound | ✅ filed |
| `phase06_backup-restore.png` | `pg_dump` → backup.sql (6443 B); DROP/CREATE portal_restore; restore via psql -q; setval ×3; COUNT(*) = 1 in restore DB; original DB still 1 | ✅ filed |
| `phase06_doc-survives-restart.png` | MinIO presigned URL still serves the uploaded PNG after restarts (AWS SigV4 link visible) | ✅ filed |

## Phase 07 — Load Balancing, Experiment A (Day 15; manual Task 7)
| Filename | Content | Status |
|---|---|---|
| `phase07_scaled-replicas.png` | Cropped montage: scale 1→2→3 with rollout status + `kubectl get pods -o wide` for each (1, 2, 3 app pods) | ✅ filed |
| `phase07_replica-ids.png` | Cropped montage of 30-request Counter results: 1 replica → 30/30 single endpoint; 2 replicas → 18/12; 3 replicas → 15/11/4 | ✅ filed |

Experiment A recorded: replicas 1 → 30 requests, 30 single endpoint · replicas 2 → 18/12 roughly even · replicas 3 → 15/11/4 roughly even, random per connection.

## Phase 08 — HPA Auto-Scaling (Day 16; manual Task 8)
| Filename | Content | Status |
|---|---|---|
| `phase08_hpa-created.png` | metrics-server addon enabled; `kubectl top pods`; `autoscale --cpu-percent=60 --min=2 --max=5`; `get hpa` shows cpu 5%/60%, 2 replicas | ✅ filed |
| `phase08_hpa-describe.png` | `describe hpa`: min 2 / max 5, current 5% (5m) / 60%, AbleToScale True, ScalingActive True, ScalingLimited False (DesiredWithinRange) | ✅ filed |
| `phase08_replica-change.png` | Under loadgen: HPA target 205%/60% → replicas 2 → 4 → 5 with pods listed at each step | ✅ filed |

## Phase 09 — Monitoring, Prometheus + Grafana (Days 17–18; manual Task 9, Milestone M4)
| Filename | Content | Status |
|---|---|---|
| `phase09_prometheus-targets.png` | Prometheus → Status → Target health at `localhost:9090/targets`: grafana, apiserver, coredns (and further down kubelet/node-exporter) targets **UP**, scrape durations shown | ✅ filed |
| `phase09_grafana-datasource.png` | Connections → Data sources: **Prometheus** at `http://monitoring-kube-prometheus-prometheus.monitoring:9090/` marked **default**, plus the test result "Successfully queried the Prometheus API." (montage) | ✅ filed |
| `phase09_dashboard-cpu-usage.png` | Grafana "Kubernetes / Compute Resources / Namespace (Pods)" — **CPU Usage** time series over **Last 15 minutes** (16:55–17:05 UTC) + CPU Quota table for minio, postgres-0, both student-portal pods (requests 100m, limits 500m) | ✅ filed |
| `phase09_dashboard-memory-usage.png` | Same dashboard, **Memory Usage (w/o cache)** panel + Memory Quota table: portal pods ~54.5 MiB each (128 Mi request, 512 Mi limit), minio 196 MiB, postgres-0 22.4 MiB | ✅ filed |
| `phase09_dashboard-idle.png` | Custom dashboard, genuinely idle: 5 ready pods, 2 app replicas, CPU **6.85 %** of requests, request-rate proxy **3.59 req/s** (last 15 min) | ✅ filed |
| `phase09_dashboard-load.png` | Same dashboard under load: 3 `loadgen` pods (58767ff7b9-mktkb / -ns554 / -pbgjv) at ~0.05 CPU each, CPU utilisation **92.5 %** of requests (18.5 % of limits), memory 65.6 % of requests | ✅ filed |
| `phase09_bottleneck.png` | Cropped stat strip at peak load: CPU utilisation **97.1 %** of requests vs **19.4 %** of limits — requests are the binding constraint, not limits | ✅ filed |

## Phase 10 — Load Testing with Locust (Days 19–21; manual Task 10, Experiment B)
| Filename | Content | Status |
|---|---|---|
| `phase10_locust-baseline.png` | 25 users / ~2 min against `http://student-portal` (in-cluster): 12.4 RPS, 1398 requests, 1 failure, p50 5 ms, p95 9 ms, p99 31 ms, avg 7.34 ms; per-endpoint breakdown for /applications, /health, /instance, /status/[id] | ✅ filed |
| `phase10_locust-baseline-rps.png` | Locust CHART "Total Requests per Second" for the same baseline run: steady ~12 RPS after ramp, failure/s line flat at 0 | ✅ filed |
| `phase10_locust-baseline-response-times.png` | Locust CHART "Response Times (ms)": p50 ~5 ms, p95 ~9–10 ms after the first-request spike (p95 92 ms at t=0), one ~24 ms p95 bump at 10:48:40 | ✅ filed |
| `phase10_locust-normal.png` | 50 users / ~3 min: 24.6 RPS, 5,384 requests, 0 failures, p50 7 ms, p95 19 ms, p99 45 ms, avg 9.38 ms, max 135 ms; header shows Users 50 / Failures 0 % | ✅ filed |
| `phase10_locust-normal-charts.png` | Same 50-user run: RPS steady ~25, response times p50 ~5 ms / p95 ~15–20 ms, Number of Users = 50 | ✅ filed |
| `phase10_locust-medium.png` | 100 users / ~3 min: 48.9 RPS, 10,084 requests, 0 failures, p50 7 ms, p95 20 ms, p99 120 ms, avg 10.93 ms, max 517 ms; header shows Users 100 / Failures 0 % | ✅ filed |
| `phase10_locust-medium-charts.png` | Same 100-user run: RPS ~49, response times, Number of Users = 100 | ✅ filed |
| `phase10_locust-max-stable.png` | Maximum stable load actually achieved: 200 users / ~3 min, 99.1 RPS, 16,515 requests, 0 failures, p50 7 ms, p95 52 ms, p99 190 ms, avg 14.48 ms, max 496 ms (stat page; user count is shown in the paired charts file) | ✅ filed |
| `phase10_locust-max-stable-charts.png` | Same 200-user run: RPS steady ~99, Number of Users = 200, response times p50 ~5 ms / p95 up to ~200 ms during ramp | ✅ filed |

## Phase 11 — Fault Tolerance & Recovery (Day 22; manual Task 11, Experiment C)
| Filename | Content | Status |
|---|---|---|
| `phase11_pod-deleted.png` | `kubectl delete pod` on one app replica; Deployment creates a replacement, both replicas Ready again, Service health check returns `{"status":"healthy"}` | ✅ filed |
| `phase11_service-continues.png` | 16 requests through the Service while one pod is deleted after request 8: **16 succeeded, 0 failed**; traffic moves to the surviving pod and then to the replacement | ✅ filed |
| `phase11_liveness-restart.png` | Liveness probe pointed at a 404 path; kubelet marks the container unhealthy, restarts it (`RESTARTS` 1), manifest re-applied and rollout completes | ✅ filed |
| `phase11_db-restart-recovery.png` | `postgres-0` deleted and recreated by the StatefulSet; PVC stays Bound; application row count still 1 and the record is intact | ✅ filed |
| `phase11_scale-down.png` | 3 → 2 replicas under traffic: 6/6 requests HTTP 200 at 3 replicas, 6/6 after scale-down; endpoints shrink to the two remaining pods | ✅ filed |
| `phase11_restore-verified.png` | `backup.sql` restored into a fresh `portal_verify` database: 1 student / 1 application / 1 document; record `1 · Cluster Test · BSc IT · Submitted` matches; original database intact | ✅ filed |

## Phase 12 — Diagram, Report, Submission, Viva (Days 23–26)
| Filename | Content | Status |
|---|---|---|
| `phase12_architecture-diagram.png` | Architecture diagram: client/Locust → Service → 2 app replicas → PostgreSQL + MinIO on PVCs, plus the Prometheus/Grafana monitoring stack and the 30080 NodePort | ✅ filed |
| `phase12_checklist-walk.png` | Final checklist walkthrough (two stacked terminal captures): node Ready v1.37.0; 5 pods Running; Deployment 2/2 + StatefulSet + Services + both PVCs Bound + HPA 4 %/60 % (2→5); endpoints 2 IPs; `/health` 200; 5 monitoring pods Running; `backup.sql` 6443 B; `.env` ignored and never tracked | ✅ filed |
| `phase12_security-env-not-committed.png` | Security sweep (captured early): `.gitignore` covers `.env`, `.venv/`, `__pycache__/`, `uploads/`, `*.pyc`; `git ls-files` and `git log --all --full-history` show no `.env` ever tracked/committed | ✅ filed |

Viva rehearsal (Day 26) is live practice, not a screenshot deliverable.

## Written deliverables

| File | Content |
|---|---|
| `docs/REPORT.md` | Full report: design, implementation, all experiments, measured results, discussion, conclusion |
| `docs/REPORT.docx` | Word version of the same report |
| `docs/checklist.md` | Submission and demonstration checklist with commands and expected values |
| `docs/portal-ui.png` | Screenshot of the signed-in student interface (Figure 2 of the report) |
| `docs/security-probe.txt` | Output of `scripts/security_probe.py`: 27/27 authorization, MIME, upload-size, login and logout checks |
| `docs/login-timing.txt` | Login latency for an unknown email versus a wrong password (medians within 10 %) |
