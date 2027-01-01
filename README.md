# Meteo-42A

Solar radiation monitoring dashboard for **Meteo-42A** datalogger archives (`.zip`, `.csv.gz`, and `.csv`).

## Privacy-First Blank Start

- Opening the website (`index.html` or `live.html`) shows **no preloaded data**.
- Readings, KPIs, and charts appear **only after you upload files** (**Load ZIP / CSV** or drag-and-drop) or select a local folder (**Choose data folder**).
- All parsing runs 100% locally inside your browser; no station files are sent to any remote server.
- Click **Clear data** at any time to reset the dashboard back to the blank screen.

## Measured Parameters & Graphs

- **Global Radiation** (`Global Radiation;solar_irradiance;Avg`, W/m^2 and daily kWh/m^2)
- **Diffuse Radiation (2 Types)**:
  - **Shadow Pyranometer** (`Diffuse Radiation (Tracker);solar_ir;Avg`, W/m^2 and daily kWh/m^2)
  - **Shadowband Pyranometer** (`Diffuse Radiation (Shadow Ring);solar_ir;Avg`, W/m^2 and daily kWh/m^2)
- **Direct Radiation** (`Direct Solar Radiation;solar_DNI;Avg`, W/m^2 and daily kWh/m^2)
- **Sunshine Hours**:
  - Intraday hourly sunshine (minutes/hour) and monthly daily sunshine (hours/day)
  - Both **Sun Sensor (CSD)** (`CSD Sun Status;other;Avg`) and **WMO Direct > 120 W/m^2** methods

## Configurable Auto-Refresh

In `live.html`, use the **Refresh every** control in the toolbar to choose any preset (`1 min`, `3 min`, `5 min`, `7 min`, `10 min`, `15 min`, `30 min`, `Off`) or enter any custom duration from `1` to `120` minutes. Your chosen interval is saved in `localStorage` and applied immediately whenever a local folder is selected via **Choose data folder** (Chrome/Edge).

## Repository Layout

- `live.html`: Dedicated blank-start upload-only dashboard with configurable refresh timer, folder watcher, ZIP/CSV upload, Clear data, accessible date picker, CSV export, and dark/light mode
- `index.html`: Dark-Tech Observatory landing page linking directly to `live.html` (no preloaded station data)
- `live_server.py` / `start_live.bat` / `update_data.py`: Optional local Python tools for automated file preparation on Windows
- `assets/`: Offline Chart.js 4.4.1, unmodified ScrollCraft engine, and WebP observatory hero plates
- `radiation_dashboard.html`: Original single-file offline dashboard
