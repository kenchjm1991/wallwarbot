@echo off
cd /d "%~dp0"
if exist "C:\msys64\ucrt64\bin\python.exe" (
    "C:\msys64\ucrt64\bin\python.exe" -B map\phong_dau.py
) else (
    python -B map\phong_dau.py
)
if errorlevel 1 pause
