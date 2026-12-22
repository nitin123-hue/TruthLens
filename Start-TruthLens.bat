@echo off
setlocal
cd /d "%~dp0"
echo TruthLens - starting the local news analyzer
if exist ".venv\Scripts\python.exe" goto setup
for %%V in (3.12 3.11 3.13) do (
    py -%%V -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        py -%%V -m venv .venv
        if not errorlevel 1 goto setup
    )
)
python -c "import sys; assert (3,11) <= sys.version_info[:2] <= (3,13)" >nul 2>&1
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto failed
:setup
if exist ".venv\ready-1" goto run
echo First run needs internet to install Python packages. Please wait.
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo installed> ".venv\ready-1"
:run
echo Keep this window open. Press Ctrl+C when done.
".venv\Scripts\python.exe" run.py
if errorlevel 1 goto failed
exit /b 0
:missing
echo Install 64-bit Python 3.12 from python.org and select Add Python to PATH.
pause
exit /b 1
:failed
echo Startup failed. Read the error above and check README.md for help.
pause
exit /b 1
