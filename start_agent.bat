@echo off
title Anytihn AI - All-in-One Autonomous AI Agent
cd /d "%~dp0"

echo ===============================================================
echo        Starting Anytihn AI - Autonomous AI Agent
echo ===============================================================

set PYTHON_CMD="%~dp0.venv\Scripts\python.exe"

if not exist %PYTHON_CMD% (
    echo Python virtualenv not found! Falling back to system python...
    set PYTHON_CMD=python
)

%PYTHON_CMD% "%~dp0run_agent.py"

pause
