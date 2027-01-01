#!/usr/bin/env python3
"""
Meteo-42A Single-Command Live Server (7-minute scheduler + instant file watcher + SSE).

Starts a local HTTP server for live.html and automatically watches a folder for
new or updated Meteo-42A .zip, .csv.gz, and .csv files. Whenever new data arrives
(or every 7 minutes on schedule), it rebuilds data/radiation_data.json atomically
and notifies connected browsers over Server-Sent Events (/api/events).

Usage:
  python live_server.py --open
  python live_server.py --source "C:\\path\\to\\meteo_files" --port 8000 --open
  python live_server.py --interval 420 --no-instant
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import threading
import time
import webbrowser
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from update_data import DEFAULT_INTERVAL_SECONDS, build_dataset, discover_files


class LiveState:
    def __init__(self, source_dir: Path, output_path: Path, interval: int, instant: bool) -> None:
        self.source_dir = source_dir.resolve()
        self.output_path = output_path.resolve()
        self.interval = max(10, interval)
        self.instant = instant

        self.lock = threading.Lock()
        self.revision = 0
        self.records_count = 0
        self.days_count = 0
        self.records_delta = 0
        self.latest_timestamp: str | None = None
        self.source_files = 0
        self.last_refresh_at: str | None = None
        self.last_changed_at: str | None = None
        self.next_refresh_ts = time.time() + self.interval
        self.last_signature: tuple[tuple[str, int, int], ...] = ()
        self.subscribers: set[queue.Queue[str]] = set()
        self.stop_event = threading.Event()

    def _scan_signature(self) -> tuple[tuple[str, int, int], ...]:
        files = discover_files(self.source_dir)
        sig: list[tuple[str, int, int]] = []
        for fpath in files:
            try:
                st = fpath.stat()
                sig.append((str(fpath), st.st_size, int(st.st_mtime_ns)))
            except OSError:
                continue
        return tuple(sig)

    def rebuild(self, trigger: str = "manual") -> dict:
        started = time.time()
        sig = self._scan_signature()
        info = build_dataset(self.source_dir, self.output_path)
        elapsed = time.time() - started
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

        with self.lock:
            prev_records = self.records_count
            new_records = int(info.get("records_count", 0))
            delta = new_records - prev_records if self.revision > 0 else 0
            changed = (
                self.revision == 0
                or delta != 0
                or info.get("latest_timestamp") != self.latest_timestamp
                or sig != self.last_signature
            )

            self.revision += 1
            self.records_count = new_records
            self.days_count = int(info.get("days_count", 0))
            self.records_delta = delta
            self.latest_timestamp = info.get("latest_timestamp")
            self.source_files = int(info.get("source_files", 0))
            self.last_refresh_at = now_iso
            if changed:
                self.last_changed_at = now_iso
            self.last_signature = sig
            self.next_refresh_ts = time.time() + self.interval

            snapshot = self._status_locked()
            snapshot["trigger"] = trigger
            snapshot["changed"] = changed
            event_payload = json.dumps(snapshot)
            dead: list[queue.Queue[str]] = []
            for q in self.subscribers:
                try:
                    q.put_nowait(event_payload)
                except queue.Full:
                    dead.append(q)
            for q in dead:
                self.subscribers.discard(q)

        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        delta_note = f" (+{delta} new)" if delta > 0 else (" (updated)" if changed and self.revision > 1 else "")
        print(
            f"[{stamp}] [{trigger}] {self.source_files} file(s), {self.days_count} days, "
            f"{self.records_count} readings{delta_note}, latest={self.latest_timestamp} ({elapsed:.2f}s)",
            flush=True,
        )
        return snapshot

    def _status_locked(self) -> dict:
        remaining = max(0, int(round(self.next_refresh_ts - time.time())))
        return {
            "mode": "live_server",
            "revision": self.revision,
            "records_count": self.records_count,
            "days_count": self.days_count,
            "records_delta": self.records_delta,
            "latest_timestamp": self.latest_timestamp,
            "source_files": self.source_files,
            "last_refresh_at": self.last_refresh_at,
            "last_changed_at": self.last_changed_at,
            "interval_seconds": self.interval,
            "next_refresh_in_seconds": remaining,
            "instant_watch": self.instant,
            "watched_source": str(self.source_dir),
        }

    def status(self) -> dict:
        with self.lock:
            return self._status_locked()

    def subscribe(self) -> queue.Queue[str]:
        q: queue.Queue[str] = queue.Queue(maxsize=16)
        with self.lock:
            self.subscribers.add(q)
        return q

    def unsubscribe(self, q: queue.Queue[str]) -> None:
        with self.lock:
            self.subscribers.discard(q)

    def watch_loop(self) -> None:
        poll_step = 5.0
        while not self.stop_event.wait(poll_step):
            now = time.time()
            if now >= self.next_refresh_ts:
                try:
                    self.rebuild(trigger="scheduled_7m")
                except Exception as exc:
                    print(f"[watch] Scheduled rebuild error: {exc}", file=sys.stderr, flush=True)
                continue
            if self.instant:
                try:
                    current_sig = self._scan_signature()
                    with self.lock:
                        prev_sig = self.last_signature
                    if current_sig != prev_sig:
                        self.rebuild(trigger="file_change")
                except Exception as exc:
                    print(f"[watch] File-change check error: {exc}", file=sys.stderr, flush=True)


def make_handler(state: LiveState, web_root: Path):
    class MeteoLiveHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web_root), **kwargs)

        def log_message(self, format: str, *args) -> None:
            # Keep console focused on live data rebuild events
            return

        def end_headers(self) -> None:
            path = urlparse(self.path).path
            if path.startswith("/data/") or path.startswith("/api/"):
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            super().end_headers()

        def _send_json(self, obj: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/status":
                self._send_json(state.status())
                return
            if parsed.path == "/api/events":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                q = state.subscribe()
                try:
                    # Send initial status immediately on connect
                    init_msg = f"event: connected\ndata: {json.dumps(state.status())}\n\n".encode("utf-8")
                    self.wfile.write(init_msg)
                    self.wfile.flush()
                    while not state.stop_event.is_set():
                        try:
                            payload = q.get(timeout=25.0)
                            msg = f"event: dataset_updated\ndata: {payload}\n\n".encode("utf-8")
                            self.wfile.write(msg)
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    state.unsubscribe(q)
                return
            super().do_GET()

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/refresh":
                snapshot = state.rebuild(trigger="manual_api")
                self._send_json(snapshot)
                return
            self.send_error(HTTPStatus.NOT_FOUND, "Unknown endpoint")

    return MeteoLiveHandler


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Single-command Meteo-42A live server (7-minute refresh + instant file watcher)."
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=Path("."),
        help="Folder where Meteo-42A .zip/.csv.gz/.csv files arrive (default: current directory)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/radiation_data.json"),
        help="Prepared JSON output path (default: data/radiation_data.json)",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind address (use 0.0.0.0 to view from other devices on the same LAN)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="HTTP port (default: 8000)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_INTERVAL_SECONDS,
        help="Scheduled refresh interval in seconds (default: 420 = 7 minutes)",
    )
    parser.add_argument(
        "--no-instant",
        action="store_true",
        help="Disable 5-second file-change detection and rebuild strictly every --interval seconds",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open live.html automatically in your default browser",
    )
    args = parser.parse_args()

    web_root = Path(__file__).resolve().parent
    state = LiveState(
        source_dir=args.source,
        output_path=args.output,
        interval=args.interval,
        instant=not args.no_instant,
    )

    state.rebuild(trigger="startup")

    watcher = threading.Thread(target=state.watch_loop, daemon=True)
    watcher.start()

    server = ThreadingHTTPServer((args.host, args.port), make_handler(state, web_root))
    url = f"http://127.0.0.1:{args.port}/live.html"
    print(f"Meteo-42A Live Server running at {url}")
    print(f"Watching folder: {state.source_dir}")
    print(
        f"Refresh mode: every {state.interval // 60}m {state.interval % 60}s"
        + (" + instant file-change detection (5s poll)" if state.instant else " (scheduled only)")
    )
    print("Press Ctrl+C to stop.", flush=True)

    if args.open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down live server...")
    finally:
        state.stop_event.set()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
