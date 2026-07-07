@echo off
cd /d "%~dp0.."
python tools\clean_build_artifacts.py %*
