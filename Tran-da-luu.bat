@echo off
cd /d "%~dp0bot-wallwar-templates\python\bot" || exit /b 1
if exist "C:\msys64\ucrt64\bin\python.exe" (
    "C:\msys64\ucrt64\bin\python.exe" -B main.py --history
) else (
    python -B main.py --history
)
if errorlevel 1 pause
