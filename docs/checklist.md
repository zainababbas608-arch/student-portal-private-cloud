# Final Checklist — Submission and Demonstration

This checklist is the last pass before submission. Each item is either verified by a command, backed by a screenshot in `screenshots/`, or marked as a known limitation.

**Evidence index:** [`../screenshots/NAMING_MAP.md`](../screenshots/NAMING_MAP.md)
**Report:** [`REPORT.md`](REPORT.md)

## 1. Deliverables

| Item | Where | Status |
|---|---|---|
| Application source | `app/` | ✅ |
| Dockerfile (multi-stage) | `Dockerfile` | ✅ |
| Kubernetes manifests | `k8s/` (postgres, minio, app deployment, app service) | ✅ |
| Load test | `loadtest/locustfile.py` | ✅ |
| Seed script | `scripts/seed.py` | ✅ |
| Screenshots, indexed | `screenshots/` + `NAMING_MAP.md` | ✅ |
| Architecture diagram | `screenshots/phase12/phase12_architecture-diagram.png` | ✅ |
| Report (Markdown) | `docs/REPORT.md` | ✅ |
| Report (Word) | `docs/REPORT.docx` | ✅ |
| README with roadmap | `README.md` | ✅ |
| Backup dump used for restore proof | `backup.sql` (6,443 bytes) | ✅ |

## 2. Cluster state

Run these from the project root. Expected values are in brackets.

```powershell
kubectl get nodes                 # [minikube  Ready  control-plane]
kubectl get pods                  # [locust, minio, postgres-0, 2x student-portal  Running]
kubectl get deploy,statefulset    # [student-portal 2/2, minio 1/1, postgres 1/1]
kubectl get pvc                   # [data-postgres-0 Bound, minio-data Bound]
kubectl get hpa                   # [student-portal  cpu: <target>/60%  2  5]
kubectl get endpoints student-portal  # [two pod IPs on port 5000]
```

- [x] Node `Ready`
- [x] All pods `Running` and `1/1` ready
- [x] Both PVCs `Bound` (1 GiB, RWO)
- [x] Service endpoint list contains the ready application pods
- [x] HPA present with min 2 / max 5 / 60 % CPU

## 3. Functional checks

```powershell
# Health through the Service (in-cluster, because the Docker driver does not expose NodePorts)
kubectl exec deploy/locust -- python -c "import urllib.request; print(urllib.request.urlopen('http://student-portal/health').read().decode())"
# -> {"status":"healthy"}

# Load balancing proof: several /instance calls return different hostnames
kubectl exec deploy/locust -- python -c "import urllib.request; [print(urllib.request.urlopen('http://student-portal/instance').read().decode()) for _ in range(6)]"

# Admin endpoint is protected
kubectl exec deploy/locust -- python -c "import urllib.request; urllib.request.urlopen('http://student-portal/admin/stats')"
# -> HTTP 401 without the token
```

- [x] `/health` returns 200
- [x] `/instance` returns different pod hostnames across calls
- [x] `/admin/stats` rejects requests without `X-Admin-Token`
- [x] Presigned document URL works while the object exists

## 4. Persistence and recovery

- [x] Database pod deleted and recreated; records intact (Phase 06 evidence)
- [x] PVC remains `Bound` across restarts
- [x] `pg_dump` backup produced and restored into `portal_verify`
- [x] Restored row counts match the source (1 student / 1 application / 1 document)
- [x] MinIO object still downloadable after restarts
- [x] `backup.sql` is a usable, non-empty dump (6,443 bytes)

## 5. Scaling

- [x] Manual scale 1 → 2 → 3 replicas, traffic distributed (Phase 07)
- [x] HPA observed CPU above target and scaled 2 → 4 → 5 (Phase 08)
- [x] HPA reported `AbleToScale`, `ScalingActive`, within range (Phase 08)
- [x] Scale-down 3 → 2 with no failed requests (Phase 11)

## 6. Monitoring

- [x] Prometheus targets `UP`
- [x] Grafana default data source is the in-cluster Prometheus
- [x] CPU and memory dashboards captured idle and under load
- [x] Bottleneck identified: ~97 % of CPU requests vs <20 % of limits
- [x] Custom overview dashboard with pod count, replica count, CPU, memory, request-rate proxy

## 7. Load testing

- [x] Baseline: 25 users, 12.4 RPS, 1,398 requests
- [x] Normal: 50 users, 24.6 RPS, 5,384 requests, 0 failures
- [x] Medium: 100 users, 48.9 RPS, 10,084 requests, 0 failures
- [x] Maximum stable tested: 200 users, 99.1 RPS, 16,515 requests, 0 failures
- [x] Response-time charts captured for each run
- [x] Report claims only measured load (no 500-user figure)

## 8. Fault tolerance

| Experiment | Verified |
|---|---|
| Delete one application pod | ✅ replacement created, Service healthy |
| Keep serving during pod replacement | ✅ 16/16 requests HTTP 200 |
| Liveness probe restarts unhealthy container | ✅ `RESTARTS` incremented, rollout restored |
| Database pod restart | ✅ records intact on PVC |
| Scale-down under traffic | ✅ 12/12 requests HTTP 200 |
| Restore backup into fresh database | ✅ counts and record contents match |

## 9. Security hygiene

- [x] `git check-ignore .env` returns `.env`
- [x] `git ls-files .env` returns nothing
- [x] `git log --all --full-history -- .env` returns nothing
- [x] No secrets in manifests; Secret objects are created imperatively
- [x] Passwords hashed with bcrypt (cost 12), verified by SQL query
- [x] No account enumeration on login
- [x] Upload MIME and size validation
- [x] Admin endpoint token-protected
- [ ] Known defect: early screenshots `phase05_docker-run.png` and `phase05_minio-bucket.png` show local development credentials. They are local-only values. Do not reuse them; be ready to explain this in the viva.

## 10. Screenshot evidence

- [x] Phases 01–10 filed
- [x] Phase 11 filed (6 experiments)
- [x] Phase 12 diagram filed
- [x] Phase 12 final checklist walk captured
- [x] `screenshots/NAMING_MAP.md` updated for every file
- [x] Filenames follow `phase##_descriptive-name.png`

## 11. Report and repository

- [x] Report includes aim, design, implementation, experiments, results, discussion, conclusion
- [x] Report numbers match the screenshots
- [x] Architecture diagram embedded in the report and referenced from the README
- [x] README roadmap marked complete
- [x] README explains the NodePort limitation and the in-cluster testing approach
- [x] `.gitignore` covers `.env`, `.venv/`, `__pycache__/`, `uploads/`, `*.pyc`
- [x] Working tree clean after the final commit
- [x] Pushed to the GitHub remote

## 12. Viva rehearsal

Be ready to answer:

1. Why two replicas, and what happens when one is deleted?
2. Why is PostgreSQL a StatefulSet rather than a Deployment?
3. How does the Service choose a pod, and what is session affinity?
4. How does the HPA decide to scale, and why did it stop at 5?
5. What is the difference between a CPU request and a CPU limit, and which one bound this workload?
6. How was the backup verified, and what would you change for production?
7. What does the liveness probe do that the readiness probe does not?
8. What are the single-node limitations of this deployment?
9. Where are credentials stored, and how do you prove `.env` was never committed?
10. Which load was actually achieved, and why is that number defensible?
