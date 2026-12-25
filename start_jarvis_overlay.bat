@echo off
title JARVIS Floating Screen Assistant
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" "%~dp0float_assistant.py"
if errorlevel 1 pause
