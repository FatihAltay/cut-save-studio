@echo off
setlocal
cd /d "%~dp0"
if not exist "development\.venv\Scripts\python.exe" goto missing
if not exist "development\run_dev.py" goto missing
"development\.venv\Scripts\python.exe" "development\run_dev.py"
set "scs_exit=%errorlevel%"
if not "%scs_exit%"=="0" pause
exit /b %scs_exit%
:missing
echo Proje Python ortami veya Modern girisi bulunamadi.
pause
exit /b 1
