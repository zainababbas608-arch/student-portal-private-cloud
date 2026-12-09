"""Build docs/SUMMARY.docx: short lab-manual summary with the eight key figures.

Needs the development extras: pip install -r requirements-dev.txt

Run from the project root:
    .venv\\Scripts\\python.exe scripts\\make_summary_docx.py
"""

import math
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
FIGDIR = ROOT / "docs" / "figures"
OUT = ROOT / "docs" / "SUMMARY.docx"


FIGURES = [
    (
        SHOTS / "phase12" / "phase12_architecture-diagram.png",
        "Three-tier architecture: client/Locust, the student-portal Service and two FastAPI replicas, "
        "PostgreSQL and MinIO on persistent volumes, and the Prometheus/Grafana monitoring stack.",
    ),
    (
        SHOTS / "phase12" / "phase12_checklist-walk.png",
        "Cluster state: node Ready, five pods Running, both PVCs Bound, HPA active, endpoints registered "
        "and /health returning 200.",
    ),
    (
        SHOTS / "phase04" / "phase04_password-hash-prefix.png",
        "Password security: hashes start with $2b$12$ and are 60 characters long, proving bcrypt cost 12 rather than plaintext storage.",
    ),
    (
        SHOTS / "phase06" / "phase06_data-survives.png",
        "Persistence: the PostgreSQL pod is deleted and recreated, the PVC stays Bound and the row counts are unchanged.",
    ),
    (
        SHOTS / "phase06" / "phase06_backup-restore.png",
        "Disaster recovery: a pg_dump backup is restored into a fresh database and the application record is verified.",
    ),
    (
        SHOTS / "phase08" / "phase08_replica-change.png",
        "Autoscaling: the HPA raises the deployment from 2 to 5 replicas as CPU crosses the 60 % target.",
    ),
    (
        SHOTS / "phase09" / "phase09_dashboard-load.png",
        "Monitoring: Grafana namespace dashboard under load, showing CPU and memory use per pod and the load generator pods.",
    ),
    (
        SHOTS / "phase10" / "phase10_locust-max-stable.png",
        "Measured capacity: 200 concurrent Locust users, about 99 requests per second, 0 % failures, median 7 ms, p95 52 ms.",
    ),
    (
        SHOTS / "phase11" / "phase11_service-continues.png",
        "Fault tolerance: 16 requests through the Service while one replica is deleted - 16 succeeded, 0 failed.",
    ),
]

SUMMARY = [
    "In this task a private cloud environment was built entirely from free and open-source tools on a single "
    "laptop running Windows 11, Docker Desktop and Minikube. The hosted application is a Student Services "
    "Portal written in Python with FastAPI and Uvicorn, backed by PostgreSQL 16 for structured records and "
    "MinIO for document storage. The application was developed locally, packaged as a multi-stage Docker image, "
    "and deployed to Kubernetes with two replicas behind a NodePort Service, health probes, resource requests "
    "and limits, and configuration supplied through a ConfigMap and Secrets so that no credentials appear in "
    "the manifests or the repository.",

    "The deployment was then tested rather than assumed to work. Load balancing across the two replicas was "
    "proven by sending requests through the Service and observing them split between pod hostnames, and the "
    "Horizontal Pod Autoscaler was shown to raise the replica count from 2 to 5 when CPU crossed its 60 % "
    "target. Data persistence was verified by deleting the PostgreSQL pod and confirming the records returned "
    "with the volume still bound, and a pg_dump backup was restored into a separate database to prove the "
    "recovery procedure. Monitoring was installed with the kube-prometheus-stack Helm chart, and Grafana "
    "dashboards showed CPU and memory use per pod both at idle and under stress, identifying CPU requests - "
    "not limits - as the binding constraint.",

    "Capacity was measured with Locust running inside the cluster so that traffic passed through the Service "
    "to both replicas. Throughput scaled almost linearly with load: 25 users produced 12.4 requests per second, "
    "50 produced 24.6, 100 produced 48.9 and 200 produced 99.1, with the median response time staying at 6-7 ms "
    "and no failures in the three larger runs. 200 concurrent users is reported as the maximum stable load "
    "actually measured; no higher figure is claimed. Six failures were then injected deliberately - pod "
    "deletion, an unhealthy liveness probe, a database pod restart, scale-down and two restore tests - and in "
    "each case Kubernetes recovered automatically while the Service continued answering requests. The main "
    "limitation is that a single-node cluster cannot survive loss of the node itself, and that the 200-user "
    "runs predate the session-authentication layer, for which a separate authenticated run at 100 users "
    "sustained 41.1 requests per second with zero failures.",
]


def base_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for section in doc.sections:
        section.top_margin = Inches(0.9)
        section.bottom_margin = Inches(0.9)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)


def add_caption(doc: Document, number: int, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(12)
    run = p.add_run(f"Figure {number}: {text}")
    run.italic = True
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor(0x40, 0x40, 0x40)


def main() -> None:
    doc = Document()
    base_styles(doc)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(2)
    run = title.add_run(
        "DESIGN AND DEPLOYMENT OF A PRIVATE CLOUD ENVIRONMENT "
        "USING FREE AND OPEN-SOURCE TOOLS"
    )
    run.bold = True
    run.font.size = Pt(15)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.paragraph_format.space_after = Pt(14)
    run = sub.add_run("Cloud Computing Lab | Zainab Abbas | December 2026")
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x40, 0x40, 0x40)

    for number, (path, caption) in enumerate(FIGURES, start=1):
        if not path.exists():
            raise FileNotFoundError(path)
        image = path
        pic = doc.add_paragraph()
        pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic.paragraph_format.space_after = Pt(2)
        with Image.open(image) as im:
            width_px, height_px = im.size
        wide = width_px / height_px > 4.0
        display = 6.6 if wide else min(6.2, 7.6 * width_px / height_px)
        pic.add_run().add_picture(str(image), width=Inches(display))
        add_caption(doc, number, caption)

    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(6)
    run = heading.add_run("SUMMARY")
    run.bold = True
    run.font.size = Pt(12)

    for text in SUMMARY:
        p = doc.add_paragraph(text)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    doc.core_properties.title = (
        "Design and Deployment of a Private Cloud Environment Using Free and Open-Source Tools"
    )
    doc.core_properties.author = "Zainab Abbas"
    doc.core_properties.subject = "Cloud Computing Open-Ended Lab"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB, {len(FIGURES)} figures)")


if __name__ == "__main__":
    main()
