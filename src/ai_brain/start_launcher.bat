@echo off
title S.W.A.M.P Detection + Plotter Launcher
echo ============================================================
echo   S.W.A.M.P Object Detection + Data Plotter Launcher
echo   Installing dependencies if needed...
echo ============================================================

:: Install all required packages
pip install -r requirements.txt --quiet

echo.
echo   Starting launcher server on http://localhost:5050
echo.
echo   Available endpoints:
echo     /start          - Start object detection (swamp_brain.py)
echo     /stop           - Stop  object detection
echo     /status         - Check detection status
echo     /plotter/start  - Launch data plotter (data_plotter.py)
echo     /plotter/stop   - Close  data plotter
echo     /plotter/status - Check  plotter status
echo.
echo   Keep this window open while using the web UI.
echo   Press Ctrl+C to stop.
echo ============================================================
echo.

:: Run the launcher from its own directory so paths resolve correctly
cd /d "%~dp0"
python launcher.py

pause
