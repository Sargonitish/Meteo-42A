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

## Automatic 7-Minute Refresh Modes

### Mode 1: Automatic File Preparation (`update_data.py`) + Web Dashboard
Run the background preparer so new `.zip` / `.csv.gz` / `.csv` files are automatically parsed into `data/radiation_data.json` every 7 minutes (420 seconds):

```bash
python update_data.py
```

Options:
- `python update_data.py --once` (prepare `data/radiation_data.json` once and exit)
- `python update_data.py --source /path/to/logger/files` (watch a specific incoming folder)
- `python update_data.py --interval 420` (custom interval in seconds; default is 420s = 7 minutes)

Serve the dashboard locally (or via GitHub Pages):

```bash
python -m http.server 8000
```

Open `http://localhost:8000/` in your browser. The dashboard automatically fetches `data/radiation_data.json` and refreshes every 7 minutes with a live countdown timer.

### Mode 2: Direct Browser Folder Watch (No Server Required)
Open `index.html` (or `radiation_dashboard.html`) in Google Chrome or Microsoft Edge and click **Choose data folder**. The browser reads nested `.zip`, `.csv.gz`, and `.csv` files directly and re-scans the folder automatically every 7 minutes.

## Repository Layout

- `live.html`: Dedicated full-screen Meteo-42A live telemetry dashboard (7-minute auto-refresh, local folder watcher, ZIP/CSV upload, accessible date picker, CSV export, light/dark mode)
- `index.html`: Dark-Tech Observatory scroll-crafted overview with layered hero, Solar Noon Scrubber, and direct launch to `live.html`
- `update_data.py`: Python script that prepares `data/radiation_data.json` every 7 minutes
- `data/radiation_data.json`: Prepared December 2026 dataset (31 days, 4,410 ten-minute records)
- `assets/`: Offline Chart.js 4.4.1, unmodified ScrollCraft engine, and WebP observatory hero plates
- `radiation_dashboard.html`: Original single-file offline dashboard
- `Radiation_data_DEC_2026.zip`: Raw December 2026 Meteo-42A archive
