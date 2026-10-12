"""Build and verify the canonical ISEF research release."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import markdown
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts/event_first_onset"
RELEASE = ROOT / "release"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def metric_table(report: dict) -> pd.DataFrame:
    records = []
    for model, values in report["models"].items():
        test = values["test"]
        records.append({"model": model, **{key: test[key] for key in
            ("average_precision", "precision", "recall", "false_positive_rate", "threshold")}})
    return pd.DataFrame(records)


def verify_paper(paper: str, report: dict) -> None:
    support = report["support"]
    required = [
        f"| Training | {support['train']['rows']} | {support['train']['positives']} |",
        f"| Validation | {support['validation']['rows']} | {support['validation']['positives']} |",
        f"| Test | {support['test']['rows']} | {support['test']['positives']} |",
        "| Weather only | 0.0279 | 0.0185 | 0.6667 | 0.3970 |",
        "| Hyperspectral only | 0.0212 | 0.0137 | 0.5556 | 0.4482 |",
        "| Combined | 0.0250 | 0.0202 | 1.0000 | 0.5456 |",
        "| Random forest | 0.0157 | 0.0116 | 1.0000 | 0.9563 |",
        "did not produce an operational fire-warning system",
    ]
    missing = [text for text in required if text not in paper]
    if missing:
        raise ValueError(f"Paper is missing generated result statements: {missing}")


def build_pdf(markdown_text: str, destination: Path) -> None:
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="PaperTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=19, leading=22, textColor=colors.HexColor("#153f4b"), alignment=TA_CENTER, spaceAfter=14))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=12, leading=14, textColor=colors.HexColor("#153f4b"), spaceBefore=10, spaceAfter=5))
    styles.add(ParagraphStyle(name="Subsection", parent=styles["Heading3"], fontSize=10.5,
        leading=12, textColor=colors.HexColor("#2f5a5f"), spaceBefore=7, spaceAfter=3))
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontSize=8.7,
        leading=11, spaceAfter=5))
    styles.add(ParagraphStyle(name="BulletSmall", parent=styles["BodySmall"], leftIndent=14,
        firstLineIndent=-7, bulletIndent=5))
    story, table_rows = [], []

    def flush_table() -> None:
        nonlocal table_rows
        if not table_rows:
            return
        if len(table_rows) > 1 and all(set(cell) <= {"-", ":", " "} for cell in table_rows[1]):
            table_rows.pop(1)
        table = Table(table_rows, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f0ee")),
            ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#a9bbb5")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.2),
            ("LEADING", (0, 0), (-1, -1), 8.5),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.extend([table, Spacer(1, 7)])
        table_rows = []

    for raw in markdown_text.splitlines():
        line = raw.strip()
        if line.startswith("|") and line.endswith("|"):
            table_rows.append([cell.strip() for cell in line.strip("|").split("|")])
            continue
        flush_table()
        if not line:
            story.append(Spacer(1, 3))
        elif line.startswith("# "):
            story.append(Paragraph(line[2:], styles["PaperTitle"]))
        elif line.startswith("## "):
            story.append(Paragraph(line[3:], styles["Section"]))
        elif line.startswith("### "):
            story.append(Paragraph(line[4:], styles["Subsection"]))
        elif line.startswith("- "):
            story.append(Paragraph("• " + line[2:], styles["BulletSmall"]))
        elif line.startswith("**") and line.endswith("**"):
            story.append(Paragraph("<b>" + line.strip("*") + "</b>", styles["BodySmall"]))
        elif line.startswith("```"):
            continue
        else:
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            safe = safe.replace("**", "")
            story.append(Paragraph(safe, styles["BodySmall"]))
    flush_table()
    document = SimpleDocTemplate(str(destination), pagesize=letter, rightMargin=.65*inch,
        leftMargin=.65*inch, topMargin=.58*inch, bottomMargin=.58*inch,
        title="Event-First Hyperspectral Vegetation-Fire Onset Prediction")
    document.build(story)


def main() -> None:
    RELEASE.mkdir(parents=True, exist_ok=True)
    report = json.loads((ARTIFACTS / "evaluation.json").read_text(encoding="utf-8"))
    feasibility = json.loads((ARTIFACTS / "feasibility.json").read_text(encoding="utf-8"))
    cohort = ARTIFACTS / "model_cohort.csv"
    if sha256(cohort) != report["cohort_sha256"] or report["support"] != feasibility["support"]:
        raise ValueError("Canonical artifacts disagree")
    paper_path = ROOT / "docs/ISEF_PAPER.md"
    paper = paper_path.read_text(encoding="utf-8")
    verify_paper(paper, report)
    css = """
    @page { size: Letter; margin: 0.72in; @bottom-right { content: counter(page); font: 9pt sans-serif; } }
    body { font-family: 'DejaVu Sans', sans-serif; color: #17231f; font-size: 9.4pt; line-height: 1.35; }
    h1 { font-size: 21pt; color: #153f4b; margin-bottom: 0.25em; }
    h2 { font-size: 13pt; color: #153f4b; border-bottom: 1px solid #9cb4b5; padding-bottom: 2px; }
    h3 { font-size: 10.5pt; color: #2f5a5f; }
    table { width: 100%; border-collapse: collapse; margin: 0.7em 0; font-size: 8.7pt; }
    th, td { border: 1px solid #b8c6c3; padding: 4px 6px; text-align: right; }
    th:first-child, td:first-child { text-align: left; }
    th { background: #e8f0ee; }
    code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.5pt; }
    blockquote { border-left: 3px solid #d66b3d; padding-left: 10px; color: #42534d; }
    """
    html_body = markdown.markdown(paper, extensions=["tables", "fenced_code", "sane_lists"])
    html = f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{html_body}</body></html>"
    html_path = RELEASE / "ISEF_PAPER.html"
    pdf_path = RELEASE / "ISEF_PAPER.pdf"
    html_path.write_text(html, encoding="utf-8")
    build_pdf(paper, pdf_path)
    table = metric_table(report)
    (RELEASE / "tables").mkdir(exist_ok=True)
    table.to_csv(RELEASE / "tables/test_metrics.csv", index=False)
    canonical = [ROOT / name for name in (
        ".gitignore", ".vscode/tasks.json", "README.md", "ENVIRONMENT.md",
        "requirements.txt", "serve_onset_demo.py", "train_event_first_onset.py",
        "CITATION.cff", "release/ISEF_CHECKLIST.md", "release/FINAL_REPOSITORY.md",
        "FINAL_RESULTS.md", "FINAL_METRICS.json", "FINAL_METRICS.csv",
        "EXPERIMENT_LOG.md", "BOTTLENECKS.md",
        "RUNTIME_AUDIT_DATASET_V2.md", "EXPERIMENT_LOG_V2.md",
    )]
    for relative in ("archive", "artifacts/event_first_onset",
                     "artifacts/final_optimization_v1", "artifacts/final_optimization_v2",
                     "artifacts/independent_holdout_v1",
                     "config", "data/pipeline",
                     "data/processed/independent_holdout_v1",
                     "data/processed/event_first_onset", "data/processed/emit_onset",
                     "docs", "labels", "models", "notebooks", "release/figures",
                     "release/runtime_audit_dataset_v2",
                     "scripts", "tests", "web"):
        canonical.extend(path for path in (ROOT / relative).rglob("*")
                         if path.is_file() and "__pycache__" not in path.parts)
    canonical.extend((html_path, pdf_path, RELEASE / "tables/test_metrics.csv"))
    canonical = sorted(set(path.resolve() for path in canonical
                           if path.name != "manifest.json"))
    manifest = {path.relative_to(ROOT).as_posix(): {"sha256": sha256(path), "bytes": path.stat().st_size}
                for path in canonical}
    payload = {"release": "event-first-emit-isef", "author": "Sri Narayana Tejaji Panda",
               "operationally_ready": False, "raw_archives_included": False,
               "prepared_event_first_and_emit_data_included": True,
               "cohort_sha256": report["cohort_sha256"], "support": report["support"], "files": manifest}
    (RELEASE / "manifest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({"paper_pdf": str(pdf_path), "files": len(manifest), "operationally_ready": False}, indent=2))


if __name__ == "__main__":
    main()
