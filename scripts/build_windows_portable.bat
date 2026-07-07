@echo off
cd /d "%~dp0.."
python tools\build_windows_portable.py %*
