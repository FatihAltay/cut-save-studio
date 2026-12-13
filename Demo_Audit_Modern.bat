@echo off
cd /d "%~dp0"
echo Isolated SOURCE test UI. Closed diagnostic quota service; not real account acceptance.
".venv\Scripts\python.exe" development\demo_manual_launch.py
pause
