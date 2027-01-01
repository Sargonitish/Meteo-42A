# Meteo-42A

Solar radiation monitoring dashboard and 7-minute auto-refresh data pipeline for **Meteo-42A** datalogger archives (`.zip`, `.csv.gz`, and `.csv`).

## Measured Parameters & Graphs

- **Global Radiation** (`Global Radiation;solar_irradiance;Avg`, W/m^2 and daily kWh/m^2)
- **Diffuse Radiation (2 Types)**:
  - **Shadow Pyranometer** (`Diffuse Radiation (Tracker);solar_ir;Avg`, W/m^2 and daily kWh/m^2)
  - **Shadowband Pyranometer** (`Diffuse Radiation (Shadow Ring);solar_ir;Avg`, W/m^2 and daily kWh/m^2)
- **Direct Radiation** (`Direct Solar Radiation;solar_DNI;Avg`, W/m^2 and daily kWh/m^2)
- **Sunshine Hours**:
  - Intraday hourly sunshine (minutes/hour) and monthly daily sunshine (hours/day)
  - Both **Sun Sensor (CSD)** (`CSD Sun Status;other;Avg`) and **WMO Direct > 120 W/m^2** methods

## Automatic 7-Minute Refresh & Live Change Modes

### Mode 1 (Recommended): Single-Command Live Server (`live_server.py` / `start_live.bat`)
Double-click `start_live.bat` on Windows, or run:

```bash
python live_server.py --open
```

To watch a custom incoming logger folder:

```bash
python live_server.py --source "C:\path\to\meteo_files" --port 8000 --open
```

What this does automatically:
- Serves `http://127.0.0.1:8000/live.html`
- Watches your folder for new/modified `.zip`, `.csv.gz`, and `.csv` files every 5 seconds AND runs a scheduled rebuild every 7 minutes (`420` seconds)
- Rebuilds `data/radiation_data.json` atomically and pushes real-time updates to `live.html` over Server-Sent Events (`/api/events`)
- Displays the **Latest reading** timestamp and **`+N new readings`** delta live in the dashboard

Use `--no-instant` if you want strictly 7-minute scheduled rebuilds only, or `--host 0.0.0.0` to view from other devices on your LAN.

### Mode 2: Standalone Data Builder (`update_data.py`)
If you only need to prepare `data/radiation_data.json` without running the web server:

```bash
python update_data.py --once
```

### Mode 3: Direct Browser Folder Watch (No Python Required)
Open `live.html` (locally or on GitHub Pages) in Google Chrome or Microsoft Edge and click **Choose data folder**. The browser reads nested `.zip`, `.csv.gz`, and `.csv` files directly and re-scans every 7 minutes.

## Repository Layout

- `live_server.py`: Single-command live HTTP server + 7-minute scheduler + 5s file-change watcher + SSE (`/api/events`, `/api/status`, `/api/refresh`)
- `start_live.bat`: One-click Windows launcher for `live_server.py --open`
- `live.html`: Dedicated full-screen Meteo-42A live telemetry dashboard with live change strip, SSE updates, 7-minute auto-refresh, folder watcher, ZIP/CSV upload, accessible date picker, CSV export, and light/dark mode
- `index.html`: Dark-Tech Observatory scroll-crafted overview with layered hero, Solar Noon Scrubber, and direct launch to `live.html`
- `update_data.py`: Core Meteo-42A archive parser and JSON builder
- `data/radiation_data.json`: Prepared December 2026 dataset (31 days, 4,410 ten-minute records)
- `assets/`: Offline Chart.js 4.4.1, unmodified ScrollCraft engine, and WebP observatory hero plates
- `radiation_dashboard.html`: Original single-file offline dashboard
- `Radiation_data_DEC_2026.zip`: Raw December 2026 Meteo-42A archive
