@echo off
cd /d "%~dp0\.."
python -m compileall easylang tests
python -m unittest discover tests
pause
