@echo off
REM Double-click to start Sanbula (same as the desktop shortcut).
start "" powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0installer\start.ps1"
