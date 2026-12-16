@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kill.ps1" %*
pause
