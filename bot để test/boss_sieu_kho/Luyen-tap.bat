@echo off
cd /d "%~dp0"
if exist "C:\msys64\ucrt64\bin\python.exe" (
  "C:\msys64\ucrt64\bin\python.exe" -B train.py
) else (
  python -B train.py
)
if errorlevel 1 pause
