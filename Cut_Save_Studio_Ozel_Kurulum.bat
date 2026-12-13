@echo off
setlocal
cd /d "%~dp0"
"development\.venv\Scripts\python.exe" -m web.private_config
pause
