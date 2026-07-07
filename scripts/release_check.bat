@echo off
cd /d "%~dp0\.."
python -m easylang release-check
pause
