@echo off
cd /d "%~dp0"
if exist "C:\msys64\ucrt64\bin\python.exe" (
    "C:\msys64\ucrt64\bin\python.exe" -B main.py
) else (
    python -B main.py
)
if errorlevel 1 pause
