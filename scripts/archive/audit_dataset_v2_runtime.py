"""Nonintrusive runtime snapshots and ETA for the active Dataset V2 extractor."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data/processed/dataset_v2"
AUDIT = ROOT / "release/runtime_audit_dataset_v2"
TOTAL_ROWS = 600_000


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def active_processes() -> list[dict]:
    rows = []
    for process in psutil.process_iter(["pid", "name", "cmdline", "create_time", "status", "num_threads"]):
        try:
            command = " ".join(process.info.get("cmdline") or [])
            if "build_dataset_v2" not in command or "--extract-features" not in command:
                continue
            cpu = process.cpu_times()
            memory = process.memory_info()
            io = process.io_counters()
            rows.append({
                "pid": process.pid, "name": process.info["name"], "command": command,
                "created_utc": datetime.fromtimestamp(process.info["create_time"], timezone.utc).isoformat(),
                "status": process.info["status"], "threads": process.info["num_threads"],
                "cpu_seconds": cpu.user + cpu.system, "rss_bytes": memory.rss, "vms_bytes": memory.vms,
                "io_read_bytes": io.read_bytes, "io_write_bytes": io.write_bytes,
                "io_read_count": io.read_count, "io_write_count": io.write_count,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return rows


def checkpoint_state() -> dict:
    checkpoints = []
    for path in sorted((PROCESSED / "checkpoints").glob("*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
            completed = datetime.fromisoformat(document["completed_utc"])
            data_path = (path.parent / document["data_file"]).resolve()
            checkpoints.append({"path": path.name, "batch_id": document["batch_id"],
                "rows": int(document["rows"]), "completed_utc": completed.isoformat(),
                "completed_epoch": completed.timestamp(), "data_file": str(data_path.relative_to(ROOT)),
                "data_bytes": data_path.stat().st_size, "data_sha256": document["data_sha256"]})
        except (OSError, KeyError, ValueError, json.JSONDecodeError) as error:
            checkpoints.append({"path": path.name, "error": str(error)})
    valid = [row for row in checkpoints if "error" not in row]
    per_year: dict[str, dict] = {}
    for row in valid:
        year = row["batch_id"][:4]
        item = per_year.setdefault(year, {"batches": 0, "rows": 0})
        item["batches"] += 1; item["rows"] += row["rows"]
    times = sorted(row["completed_epoch"] for row in valid)
    gaps = [right-left for left, right in zip(times, times[1:]) if right >= left]
    return {"valid_batches": len(valid), "completed_rows": sum(row["rows"] for row in valid),
        "invalid_checkpoints": [row for row in checkpoints if "error" in row],
        "data_bytes": sum(row["data_bytes"] for row in valid), "per_year": per_year,
        "first_completed_utc": valid[0]["completed_utc"] if valid else None,
        "last_completed_utc": valid[-1]["completed_utc"] if valid else None,
        "batch_gap_seconds": {"median": statistics.median(gaps) if gaps else None,
            "p90": float(__import__('numpy').quantile(gaps, .9)) if gaps else None,
            "minimum": min(gaps) if gaps else None, "maximum": max(gaps) if gaps else None},
        "latest_batches": valid[-5:]}


def snapshot() -> Path:
    AUDIT.mkdir(parents=True, exist_ok=True)
    disk = shutil.disk_usage(ROOT)
    net = psutil.net_io_counters()
    payload = {"captured_utc": utc_now(), "captured_epoch": time.time(),
        "processes": active_processes(), "checkpoints": checkpoint_state(),
        "system": {"cpu_percent_instant": psutil.cpu_percent(interval=None),
            "memory": dict(psutil.virtual_memory()._asdict()),
            "disk": {"total": disk.total, "used": disk.used, "free": disk.free},
            "network": {"bytes_sent": net.bytes_sent, "bytes_recv": net.bytes_recv,
                        "packets_sent": net.packets_sent, "packets_recv": net.packets_recv}}}
    name = datetime.now(timezone.utc).strftime("snapshot_%Y%m%dT%H%M%S%fZ.json")
    path = AUDIT / name
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"snapshot": str(path), "captured_utc": payload["captured_utc"],
        "active_processes": len(payload["processes"]), "batches": payload["checkpoints"]["valid_batches"],
        "rows": payload["checkpoints"]["completed_rows"]}, indent=2))
    return path


def report() -> dict:
    paths = sorted(AUDIT.glob("snapshot_*.json"))
    if len(paths) < 2:
        raise ValueError("At least two runtime snapshots are required.")
    first, last = [json.loads(path.read_text(encoding="utf-8")) for path in (paths[0], paths[-1])]
    elapsed = last["captured_epoch"] - first["captured_epoch"]
    rows_delta = last["checkpoints"]["completed_rows"] - first["checkpoints"]["completed_rows"]
    batches_delta = last["checkpoints"]["valid_batches"] - first["checkpoints"]["valid_batches"]
    rows_per_second = rows_delta / elapsed if elapsed > 0 else 0
    remaining = max(0, TOTAL_ROWS - last["checkpoints"]["completed_rows"])
    eta_seconds = remaining / rows_per_second if rows_per_second > 0 else None
    first_process = {row["pid"]: row for row in first["processes"]}
    process_rates = []
    for row in last["processes"]:
        old = first_process.get(row["pid"])
        if old:
            process_rates.append({"pid": row["pid"], "cpu_core_equivalent": (row["cpu_seconds"]-old["cpu_seconds"])/elapsed,
                "io_read_bytes_per_second": (row["io_read_bytes"]-old["io_read_bytes"])/elapsed,
                "io_write_bytes_per_second": (row["io_write_bytes"]-old["io_write_bytes"])/elapsed,
                "rss_bytes": row["rss_bytes"], "threads": row["threads"]})
    network = {key + "_per_second": (last["system"]["network"][key]-first["system"]["network"][key])/elapsed
               for key in ("bytes_sent", "bytes_recv")}
    payload = {"first_snapshot": paths[0].name, "last_snapshot": paths[-1].name,
        "elapsed_seconds": elapsed, "rows_delta": rows_delta, "batches_delta": batches_delta,
        "rows_per_second": rows_per_second, "batches_per_minute": batches_delta/elapsed*60 if elapsed else 0,
        "completed_rows": last["checkpoints"]["completed_rows"], "total_rows": TOTAL_ROWS,
        "completion_fraction": last["checkpoints"]["completed_rows"]/TOTAL_ROWS,
        "remaining_rows": remaining, "eta_seconds": eta_seconds,
        "eta_hours": eta_seconds/3600 if eta_seconds is not None else None,
        "projected_completion_utc": datetime.fromtimestamp(last["captured_epoch"]+eta_seconds, timezone.utc).isoformat() if eta_seconds is not None else None,
        "process_rates": process_rates, "system_network_rates_not_process_attributable": network,
        "batch_gap_seconds_all_completed": last["checkpoints"]["batch_gap_seconds"],
        "invalid_checkpoints": last["checkpoints"]["invalid_checkpoints"],
        "bottleneck_interpretation": "Low CPU and disk rates with long checkpoint gaps indicates remote Earth Engine request latency; system network counters include unrelated traffic.",
        "per_feature_latency_limitation": "All predictor bands are evaluated in one server-side image request per batch; feature-specific latency cannot be separated from existing checkpoints.",
    }
    (AUDIT / "runtime_report.json").write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, allow_nan=False))
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--snapshot", action="store_true")
    modes.add_argument("--report", action="store_true")
    arguments = parser.parse_args()
    snapshot() if arguments.snapshot else report()


if __name__ == "__main__":
    main()
