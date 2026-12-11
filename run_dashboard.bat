@echo off
rem Double-click to open the dashboard. The first run installs what it needs (internet required).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv || python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (rmdir /s /q .venv & pause & exit /b 1)
)
".venv\Scripts\python.exe" -m streamlit run app.py
pause
