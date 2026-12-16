@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0startup.ps1" %*
pause
