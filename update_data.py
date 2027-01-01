#!/usr/bin/env python3
"""
Meteo-42A Solar Radiation Data Preparer (7-minute auto-refresh pipeline).

Scans a source directory (or archive) for Meteo-42A .zip, .csv.gz, and .csv files,
extracts Global Radiation, Diffuse Radiation (Shadow Pyranometer / Tracker and
Shadowband Pyranometer / Shadow Ring), Direct Solar Radiation, and Sunshine Status,
and writes a compact JSON bundle to data/radiation_data.json.

Usage:
  python update_data.py --once                  # Build JSON once and exit
  python update_data.py                         # Run continuously every 7 minutes
  python update_data.py --source ./incoming     # Watch a custom data folder
  python update_data.py --interval 420          # Custom refresh interval (seconds)
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import re
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_INTERVAL_SECONDS = 7 * 60  # 7 minutes
TIMESTAMP_RE = re.compile(r"^(\d{4}-\d\d-\d\d) (\d\d:\d\d)")

COLUMNS = {
    "global": "Global Radiation;solar_irradiance;Avg",
    "dif_shadow": "Diffuse Radiation (Tracker);solar_ir;Avg",
    "dif_shadowband": "Diffuse Radiation (Shadow Ring);solar_ir;Avg",
    "direct": "Direct Solar Radiation;solar_DNI;Avg",
    "sun": "CSD Sun Status;other;Avg",
}


def parse_csv_text(text: str, rows: dict[str, dict[str, float | None]]) -> None:
    lines = text.splitlines()
    if not lines:
        return
    header = lines[0].lstrip("\ufeff").split(",")
    col_indices: list[tuple[str, int]] = []
    for key, col_name in COLUMNS.items():
        if col_name in header:
            col_indices.append((key, header.index(col_name)))
    if not col_indices:
        return

    for line in lines[1:]:
        match = TIMESTAMP_RE.match(line)
        if not match:
            continue
        parts = line.split(",")
        rec: dict[str, float | None] = {}
        for key, idx in col_indices:
            raw = parts[idx].strip() if idx < len(parts) else ""
            if not raw:
                rec[key] = None
            else:
                try:
                    val = float(raw)
                    rec[key] = round(val, 3) if val == val else None
                except ValueError:
                    rec[key] = None
        rows[f"{match.group(1)} {match.group(2)}"] = rec


def parse_bytes(
    name: str,
    payload: bytes,
    rows: dict[str, dict[str, float | None]],
    problems: list[str],
) -> None:
    lower = name.lower()
    if lower.endswith(".zip"):
        try:
            with zipfile.ZipFile(io.BytesIO(payload)) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    inner = info.filename
                    if inner.lower().endswith((".zip", ".gz", ".csv")):
                        parse_bytes(inner, zf.read(info), rows, problems)
        except Exception as exc:
            problems.append(f"{name}: {exc}")
    elif lower.endswith(".gz"):
        try:
            raw = gzip.decompress(payload)
            parse_csv_text(raw.decode("utf-8-sig", errors="replace"), rows)
        except Exception as exc:
            problems.append(f"{name}: {exc}")
    elif lower.endswith(".csv"):
        parse_csv_text(payload.decode("utf-8-sig", errors="replace"), rows)


def discover_files(source_dir: Path) -> list[Path]:
    found: list[Path] = []
    for root, dirs, files in os.walk(source_dir):
        # Skip internal output, git, and asset directories
        dirs[:] = [
            d for d in dirs if d not in {".git", "assets", "data", "analysis_output", "__pycache__"}
        ]
        for fname in files:
            if fname.lower().endswith((".zip", ".gz", ".csv")):
                found.append(Path(root) / fname)
    found.sort(key=lambda p: p.stat().st_mtime)
    return found


def build_dataset(source_dir: Path, output_path: Path) -> dict:
    files = discover_files(source_dir)
    merged: dict[str, dict[str, float | None]] = {}
    problems: list[str] = []

    for fpath in files:
        try:
            parse_bytes(fpath.name, fpath.read_bytes(), merged, problems)
        except Exception as exc:
            problems.append(f"{fpath.name}: {exc}")

    sorted_stamps = sorted(merged.keys())
    days: dict[str, dict[str, list]] = {}
    for stamp in sorted_stamps:
        date_str, time_str = stamp.split(" ")
        day = days.get(date_str)
        if day is None:
            day = {"time": []}
            for key in COLUMNS:
                day[key] = []
            days[date_str] = day
        day["time"].append(time_str)
        rec = merged[stamp]
        for key in COLUMNS:
            day[key].append(rec.get(key))

    payload = {
        "station": "Meteo-42A (G261055)",
        "timezone": "UTC+05:30",
        "refresh_interval_seconds": DEFAULT_INTERVAL_SECONDS,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_files": len(files),
        "days_count": len(days),
        "records_count": len(merged),
        "latest_timestamp": sorted_stamps[-1] if sorted_stamps else None,
        "problems": problems,
        "days": days,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    tmp_path.replace(output_path)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepare Meteo-42A radiation JSON data every 7 minutes."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("."),
        help="Directory containing Meteo-42A .zip/.csv.gz/.csv files (default: current directory)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/radiation_data.json"),
        help="Output JSON file path (default: data/radiation_data.json)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_INTERVAL_SECONDS,
        help="Refresh interval in seconds (default: 420 = 7 minutes)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Build the dataset once and exit",
    )
    args = parser.parse_args()

    while True:
        started = time.time()
        info = build_dataset(args.source, args.output)
        elapsed = time.time() - started
        print(
            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
            f"Prepared {args.output} ({info['source_files']} source file(s), "
            f"{info['days_count']} days, {info['records_count']} records) in {elapsed:.2f}s"
        )
        if info["problems"]:
            print("Warnings:", "; ".join(info["problems"]), file=sys.stderr)
        if args.once:
            return 0
        sleep_for = max(1.0, args.interval - elapsed)
        print(f"Next automatic preparation in {int(sleep_for // 60)}m {int(sleep_for % 60)}s...")
        try:
            time.sleep(sleep_for)
        except KeyboardInterrupt:
            print("\nStopped.")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
