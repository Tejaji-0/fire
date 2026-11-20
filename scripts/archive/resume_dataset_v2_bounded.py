"""Resume Dataset V2 extraction with bounded EE transport; never run in parallel."""

from __future__ import annotations

import argparse
from pathlib import Path

import ee
import psutil

from scripts import build_dataset_v2 as build


def other_extractors() -> list[dict]:
    current = psutil.Process().pid
    rows = []
    for process in psutil.process_iter(["pid", "cmdline"]):
        try:
            command = " ".join(process.info.get("cmdline") or [])
            if (process.pid != current and "build_dataset_v2" in command
                    and "--extract-features" in command):
                rows.append({"pid": process.pid, "command": command})
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return rows


def configure_bounded_initialize(deadline_ms: int, retries: int):
    original = ee.Initialize

    def initialize(*args, **kwargs):
        result = original(*args, **kwargs)
        ee.data.setMaxRetries(retries)
        ee.data.setDeadline(deadline_ms)
        return result

    return initialize


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deadline-ms", type=int, default=120000)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--years", nargs="+", type=int, default=[2018, 2019, 2020, 2021, 2022, 2023])
    arguments = parser.parse_args(argv)
    active = other_extractors()
    if active:
        raise RuntimeError(f"Refusing duplicate extraction; active processes: {active}")
    if not 1000 <= arguments.deadline_ms <= 300000 or not 0 <= arguments.retries <= 3:
        raise ValueError("Bounded transport settings are outside the reviewed limits.")
    config = build.load_config()
    original_initialize = ee.Initialize
    ee.Initialize = configure_bounded_initialize(arguments.deadline_ms, arguments.retries)
    try:
        build.extract_features(config, arguments.years, resume=True)
    finally:
        ee.Initialize = original_initialize


if __name__ == "__main__":
    main()
