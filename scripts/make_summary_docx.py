"""Build docs/SUMMARY.docx: short lab-manual summary with the key figures.

Needs the development extras: pip install -r requirements-dev.txt

Run from the project root:
    .venv\\Scripts\\python.exe scripts\\make_summary_docx.py
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "screenshots"
OUT = ROOT / "docs" / "SUMMARY.docx"

# (image, caption, width in inches) - kept small so the whole document is ~3 pages
FIGURES = [
    (
        SHOTS / "phase12" / "phase12_architecture-diagram.png",
        "Three-tier architecture: client/Locust, the student-portal Service and two FastAPI replicas, "
        "PostgreSQL and MinIO on persistent volumes, and the Prometheus/Grafana monitoring stack.",
        4.6,
    ),
    (
        SHOTS / "phase05" / "phase05_pods-wide.png",
        "Cluster running: MinIO, postgres-0 and two student-portal replicas Running on the Minikube node.",
        5.6,
    ),
    (
        SHOTS / "phase04" / "phase04_password-hash-prefix.png",
        "Password security: hashes start with $2b$12$ and are 60 characters long, proving bcrypt cost 12 "
        "rather than plaintext storage.",
        5.6,
    ),
    (
        SHOTS / "phase08" / "phase08_replica-change.png",
        "Autoscaling: the HPA raises the deployment from 2 to 5 replicas as CPU crosses the 60 % target.",
        3.8,
    ),
    (
        SHOTS / "phase09" / "phase09_dashboard-load.png",
        "Monitoring: Grafana namespace dashboard under load, showing CPU and memory use per pod.",
        4.2,
    ),
    (
        SHOTS / "phase10" / "phase10_locust-max-stable.png",
        "Measured capacity: 200 concurrent Locust users, about 99 requests per second, 0 % failures, "
        "median 7 ms, p95 52 ms.",
        4.2,
    ),
    (
        SHOTS / "phase11" / "phase11_service-continues.png",
        "Fault tolerance: 16 requests through the Service while one replica is deleted - 16 succeeded, "
        "0 failed.",
        4.2,
    ),
]

SUMMARY = [
    "A private cloud was built entirely from free and open-source tools on one laptop running Windows 11, "
    "Docker Desktop and Minikube. The hosted application is a Student Services Portal written in Python with "
    "FastAPI and Uvicorn, backed by PostgreSQL 16 for records and MinIO for document storage. It was packaged "
    "as a multi-stage Docker image and deployed to Kubernetes with two replicas behind a NodePort Service, "
    "health probes, resource requests and limits, and configuration supplied through a ConfigMap and Secrets "
    "so that no credentials appear in the manifests or the repository.",

    "The deployment was tested rather than assumed to work. Requests through the Service split between the "
    "two pod hostnames, and the Horizontal Pod Autoscaler raised the replica count from 2 to 5 when CPU "
    "crossed its 60 % target. Records survived deletion of the PostgreSQL pod because the data lives on a "
    "PersistentVolumeClaim, and a pg_dump backup was restored into a separate database to prove the recovery "
    "procedure. Prometheus and Grafana, installed with the kube-prometheus-stack Helm chart, showed CPU and "
    "memory use per pod at idle and under load, identifying CPU requests - not limits - as the binding "
    "constraint.",

    "Capacity was measured with Locust running inside the cluster. Throughput scaled almost linearly: 25 users "
    "produced 12.4 requests per second, 50 produced 24.6, 100 produced 48.9 and 200 produced 99.1, with the "
    "median response time at 6-7 ms and no failures in the three larger runs. 200 concurrent users is reported "
    "as the maximum stable load actually measured; no higher figure is claimed. Six failures were then injected "
    "deliberately - pod deletion, an unhealthy liveness probe, a database pod restart, scale-down and two "
    "restore tests - and Kubernetes recovered automatically each time while the Service kept answering. The "
    "main limitations are that a single-node cluster cannot survive loss of the node itself, and that the "
    "200-user runs predate the session-authentication layer, for which a separate authenticated run at 100 "
    "users sustained 41.1 requests per second with zero failures.",
]


def base_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(3)
    normal.paragraph_format.line_spacing = 1.0
    for section in doc.sections:
        section.top_margin = Inches(0.7)
        section.bottom_margin = Inches(0.7)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)


def add_caption(doc: Document, number: int, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run(f"Figure {number}: {text}")
    run.italic = True
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor(0x40, 0x40, 0x40)


def main() -> None:
    doc = Document()
    base_styles(doc)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(1)
    run = title.add_run(
        "DESIGN AND DEPLOYMENT OF A PRIVATE CLOUD ENVIRONMENT "
        "USING FREE AND OPEN-SOURCE TOOLS"
    )
    run.bold = True
    run.font.size = Pt(13.5)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.paragraph_format.space_after = Pt(8)
    run = sub.add_run("Cloud Computing Lab | Zainab Abbas | December 2026")
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor(0x40, 0x40, 0x40)

    for number, (path, caption, width) in enumerate(FIGURES, start=1):
        if not path.exists():
            raise FileNotFoundError(path)
        with Image.open(path) as im:
            width_px, height_px = im.size
        # never let a figure overflow the page height
        width = min(width, 7.6 * width_px / height_px)
        pic = doc.add_paragraph()
        pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic.paragraph_format.space_after = Pt(1)
        pic.add_run().add_picture(str(path), width=Inches(width))
        add_caption(doc, number, caption)

    doc.add_page_break()

    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(2)
    run = heading.add_run("SUMMARY")
    run.bold = True
    run.font.size = Pt(11.5)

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
