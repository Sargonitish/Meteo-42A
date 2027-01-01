@echo off
cd /d "%~dp0"
echo Starting Meteo-42A Live Server (7-minute refresh + instant file watcher)...
python live_server.py --open %*
pause
