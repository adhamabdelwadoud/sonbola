@echo off
REM Double-click to install Sanbula (opens the installer window).
start "" powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0installer\install.ps1"
