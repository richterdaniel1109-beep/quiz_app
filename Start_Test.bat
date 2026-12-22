@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Die virtuelle Umgebung fehlt. Erwartet wird .venv\Scripts\python.exe
  pause
  exit /b 1
)

echo Quiz-App wird gestartet. Dieses Fenster offen lassen, solange die App laufen soll.
".venv\Scripts\python.exe" -m streamlit run "src\web_app.py" --browser.gatherUsageStats=false
if errorlevel 1 pause
