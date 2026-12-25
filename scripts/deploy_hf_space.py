"""Deploy the demo (web app + model API, see Dockerfile) to a Hugging Face Docker Space.

Usage (after `huggingface-cli login` with a write token):
    python scripts/deploy_hf_space.py [space-name]

Stages only the files the Docker build needs into a temp folder and uploads them;
Hugging Face then builds and runs the container. URL: https://<user>-<space-name>.hf.space
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parent.parent
SPACE_NAME = sys.argv[1] if len(sys.argv) > 1 else "wildfire-hsi-demo"

# Mirrors the allow-list in .dockerignore.
INCLUDE = [
    "Dockerfile",
    "requirements-api.txt",
    "api",
    "web",
    "artifacts/multimodal_demo_v1",
    "data/processed/multimodal_demo_v1/cohort_2023.parquet",
    "data/reference/natural_earth",
    "data/live_cache",
]
SKIP = shutil.ignore_patterns("node_modules", "dist", "__pycache__", "*.pyc")

SPACE_README = """---
title: Wildfire HSI Demo
emoji: 🔥
colorFrom: red
colorTo: yellow
sdk: docker
app_port: 8080
pinned: false
license: mit
short_description: Hyperspectral imaging for multimodal wildfire prediction
---

Interactive demo for *Hyperspectral Imaging for Multimodal Wildfire Prediction*:
a live global fire-risk forecast, a replay of the 2023 Western US season, and a
"what-if" panel that re-scores a cell when weather or fuel moisture changes.
API docs are at `/docs`.
"""


def main() -> None:
    api = HfApi()
    user = api.whoami()["name"]
    repo_id = f"{user}/{SPACE_NAME}"

    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for rel in INCLUDE:
            src, dst = ROOT / rel, stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst, ignore=SKIP)
            else:
                shutil.copy2(src, dst)
        (stage / "README.md").write_text(SPACE_README, encoding="utf-8")

        api.create_repo(repo_id, repo_type="space", space_sdk="docker", exist_ok=True)
        api.upload_folder(
            folder_path=stage, repo_id=repo_id, repo_type="space",
            commit_message="Deploy wildfire demo",
        )

    print(f"Space:   https://huggingface.co/spaces/{repo_id}")
    print(f"App URL: https://{user.lower()}-{SPACE_NAME}.hf.space")


if __name__ == "__main__":
    main()
