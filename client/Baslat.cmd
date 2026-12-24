@echo off
cd /d "%~dp0"
if exist ".runtime\Scripts\python.exe" (
    ".runtime\Scripts\python.exe" main.py
) else (
    python main.py
)
if errorlevel 1 pause
