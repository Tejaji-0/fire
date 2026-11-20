"""Build a complete, human-readable inventory of workspace files."""

from __future__ import annotations

import csv
import mimetypes
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "FILE_INVENTORY.csv"


def git_paths(*args: str) -> set[str]:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return {line.replace("\\", "/") for line in result.stdout.splitlines() if line}


def file_type(path: Path) -> str:
    suffix = path.suffix.lower()
    names = {
        ".csv": "CSV data",
        ".gz": "Gzip archive",
        ".json": "JSON data",
        ".jsonl": "JSON Lines data",
        ".md": "Markdown document",
        ".pdf": "PDF document",
        ".py": "Python source",
        ".joblib": "Serialized model",
        ".pkl": "Serialized Python data",
        ".tif": "GeoTIFF raster",
        ".tiff": "GeoTIFF raster",
        ".zip": "ZIP archive",
        ".txt": "Text document",
        ".yaml": "YAML configuration",
        ".yml": "YAML configuration",
        ".cff": "Citation metadata",
        ".html": "HTML document",
        ".js": "JavaScript source",
        ".css": "CSS stylesheet",
        ".npy": "NumPy array",
        ".npz": "NumPy archive",
        ".parquet": "Parquet data",
    }
    if path.name == "requirements.txt":
        return "Dependency specification"
    return names.get(suffix, mimetypes.guess_type(path.name)[0] or "Binary/other file")


def describe(relative: str) -> str:
    name = Path(relative).name.lower()
    if relative == "FILE_INVENTORY.csv":
        return "Complete generated workspace file inventory"
    if relative.startswith("submission/isef/paper/"):
        return "Judge-facing ISEF paper, abstract, or project summary"
    if relative.startswith("submission/isef/forms/"):
        return "ISEF forms guidance; not a signed official form"
    if relative.startswith("submission/isef/reports/"):
        return "Staged scientific result or audit report"
    if relative.startswith("submission/isef/artifacts/"):
        return "Compact staged evidence used to reproduce reported metrics"
    if relative.startswith("submission/isef/code/"):
        return "Frozen staged analysis code or configuration"
    if relative.startswith("submission/isef/tests/"):
        return "Staged reproducibility test"
    if relative.startswith("submission/isef/environment/"):
        return "Staged provenance, dependency, or environment record"
    if relative.startswith("submission/isef/"):
        return "ISEF submission package infrastructure"
    if relative.startswith("release/"):
        return "Generated full research release copy"
    if relative.startswith("data/raw/"):
        return "Raw source-data cache; excluded from the ISEF package"
    if relative.startswith("data/processed/"):
        return "Derived research data; generally replaced by compact evidence"
    if relative.startswith("data/checkpoints/") or "checkpoint" in relative.lower():
        return "Restart checkpoint for interrupted data processing"
    if relative.startswith("artifacts/"):
        return "Model, prediction, metric, or audit artifact"
    if relative.startswith("scripts/"):
        return "Research pipeline, experiment, audit, or packaging script"
    if relative.startswith("tests/"):
        return "Repository validation or reproducibility test"
    if relative.startswith("config/"):
        return "Frozen experiment or data-acquisition configuration"
    if relative.startswith("docs/"):
        return "Research documentation or submission source"
    if relative.startswith("models/"):
        return "Model implementation source"
    if relative.startswith(".vscode/"):
        return "Local VS Code workspace configuration"
    if "__pycache__" in relative or name.endswith((".pyc", ".pyo")):
        return "Generated Python bytecode cache"
    if name.startswith("readme"):
        return "Repository overview and usage documentation"
    return "Project source, documentation, data, or generated research file"


def isef_need(relative: str) -> str:
    required = {
        "submission/isef/paper/ISEF_PAPER.pdf",
        "submission/isef/paper/ABSTRACT.md",
        "submission/isef/manifest.json",
    }
    recommended = {
        "submission/isef/paper/ISEF_PAPER.md",
        "submission/isef/paper/PROJECT_SUMMARY.md",
        "submission/isef/README.md",
        "submission/isef/verify_submission.py",
        "submission/isef/environment/AI_ASSISTANCE_DISCLOSURE.md",
        "submission/isef/environment/DATA_PROVENANCE.md",
        "submission/isef/reports/FINAL_RESULTS_V2.md",
        "submission/isef/reports/LOCAL_HISTORY_MODEL_V1.md",
        "submission/isef/reports/ONSET_IDENTIFIABILITY_AUDIT_V1.md",
    }
    if relative in required:
        return "Yes - core submission"
    if relative in recommended:
        return "Yes - recommended evidence"
    if relative.startswith("submission/isef/forms/"):
        return "Reference only - official signed forms still required"
    if relative.startswith("submission/isef/"):
        return "Supporting reproducibility"
    if relative.startswith("release/"):
        return "No - duplicate release copy"
    if relative.startswith(("data/raw/", "data/checkpoints/")):
        return "No - provenance only"
    if relative.startswith("data/processed/"):
        return "No - compact evidence preferred"
    if relative.startswith((".vscode/", ".pytest_cache/")) or "__pycache__" in relative:
        return "No - local/generated"
    if relative == "LOCAL_FUEL_AUGMENTATION_V1.md":
        return "Yes - recommended, not yet staged"
    return "Supporting development record"


def main() -> None:
    tracked = git_paths("ls-files")
    visible = git_paths("ls-files", "--cached", "--others", "--exclude-standard")
    files = [
        path
        for path in ROOT.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(ROOT).parts
    ]
    if OUTPUT not in files:
        files.append(OUTPUT)

    rows = []
    for path in sorted(files, key=lambda item: item.relative_to(ROOT).as_posix().lower()):
        relative = path.relative_to(ROOT).as_posix()
        status = "tracked" if relative in tracked else "untracked" if relative in visible else "ignored"
        rows.append(
            {
                "file_name": relative,
                "type": file_type(path),
                "description": describe(relative),
                "needed_for_isef": isef_need(relative),
                "repository_status": status,
                "size_bytes": path.stat().st_size if path.exists() else "generated output",
            }
        )

    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows):,} file records to {OUTPUT.name}")


if __name__ == "__main__":
    main()