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
| Load test (authenticated task mix) | `loadtest/locustfile.py` | ✅ |
| Seed script | `scripts/seed.py` | ✅ |
| Authorization probe | `scripts/security_probe.py` + `docs/security-probe.txt` (27/27) | ✅ |
| Login-timing evidence | `docs/login-timing.txt` (unknown vs wrong-password medians within 10 %) | ✅ |
| License | `LICENSE` (MIT) | ✅ |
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
kubectl get pods                  # [locust, minio, postgres-0, student-portal x2-5 (HPA)  Running]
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

# Access control: data endpoints need a session token
$body = @{ name='Demo Student'; email="demo.$([int](Get-Date -UFormat %s))@example.com"; password='demo-pass-123' } | ConvertTo-Json
$session = Invoke-RestMethod -Method Post http://localhost:8080/register -ContentType application/json -Body $body
$headers = @{ Authorization = "Bearer $($session.token)" }
Invoke-RestMethod -Headers $headers http://localhost:8080/applications   # -> [] (own rows only)
(Invoke-WebRequest http://localhost:8080/applications).StatusCode        # -> 401 without the token

# Full authorization probe (two students, ownership, MIME, admin token, logout)
$env:PORTAL_ADMIN_TOKEN = '<admin token>'
python scripts/security_probe.py   # -> 27/27 checks passed
```

- [x] `/health` returns 200
- [x] `/instance` returns different pod hostnames across calls
- [x] `/admin/stats` rejects requests without `X-Admin-Token`
- [x] Anonymous `/applications`, `/status/{id}`, `/me` and document download return `401`
- [x] A bearer token returns only the caller's rows
- [x] Another student's application/document returns `403` or `404`, never data
- [x] `scripts/security_probe.py` reports 27/27 checks passed
- [x] Upload bytes are sniffed: HTML as `image/png` → `415`, PNG as `application/pdf` → `400`
- [x] Presigned document URL requires the owner's token and expires after one hour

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
- [x] The 25–200 user table is labelled as the pre-authentication build
- [x] Authenticated re-run: 100 users, 41.1 RPS, 6,161 requests, 0 failures, HPA 2 → 5
- [x] Login cost measured separately (bcrypt p50 2.5 s during the ramp)

## 8. Fault tolerance

| Experiment | Verified |
|---|---|
| Delete one application pod | ✅ replacement created, Service healthy |
| Keep serving during pod replacement | ✅ 16/16 requests HTTP 200 |
| Liveness probe restarts unhealthy container | ✅ `RESTARTS` incremented, rollout restored |
| Database pod restart | ✅ records intact on PVC |
| Scale-down under traffic | ✅ 6/6 requests HTTP 200 before and after |
| Restore backup into fresh database | ✅ counts and record contents match |

## 9. Security hygiene

- [x] `git check-ignore .env` returns `.env`
- [x] `git ls-files .env` returns nothing
- [x] `git log --all --full-history -- .env` returns nothing
- [x] No secrets in manifests; Secret objects are created imperatively
- [x] `app/config.py` has **no fallback credentials**; a missing variable stops startup
- [x] `.env.example` lists every required key with placeholder values
- [x] Passwords hashed with bcrypt (cost 12), verified by SQL query
- [x] No account enumeration on login (same error **and** same bcrypt cost for unknown emails)
- [x] Session tokens: 32-byte random, only SHA-256 digest stored, 12-hour expiry
- [x] Pre-existing mixed-case emails normalised by `init_db()` (`UPDATE students SET email = lower(email)`)
- [x] `sessions` row is deleted by `POST /logout`
- [x] Every data endpoint requires `Authorization: Bearer`
- [x] Ownership enforced in SQL, not from client-supplied ids
- [x] Upload type sniffed from bytes; declared-type mismatch rejected
- [x] Oversized upload rejected with `413` after reading only `MAX_SIZE + 1` bytes
- [x] Admin token compared with `hmac.compare_digest`
- [x] Container runs as non-root UID 10001
- [x] `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` headers set
- [x] `requirements.txt` is UTF-8 (no UTF-16), pins a working set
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
- [x] `LICENSE` (MIT) present and detected by GitHub
- [x] Repository description and topics set on GitHub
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
11. Login returns a token — what stops me from reading another student's document with a guessed id?
12. Why store only a SHA-256 digest of the session token instead of the token itself?
13. How do you know the uploaded file is really a PNG, and why not trust `Content-Type`?
14. Why did a 1 s liveness timeout restart healthy pods, and what did you change?
15. What is the remaining security risk of keeping the token in `localStorage`?
16. An unknown email still takes about as long as a wrong password — why, and what would happen if it did not?
17. What happens to accounts created before e-mail lookup became lowercase?
